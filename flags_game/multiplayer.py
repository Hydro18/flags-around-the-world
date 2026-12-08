# multiplayer rooms, independent from the interface.
# all the players of a room see the same flags; a turn ends when every player has submitted,
# then the host starts the next one. When a game is over the same room can be used again ("play again"):
# it goes back to the lobby as soon as the first player comes back, keeping its code.
# Rooms live in the memory of the server (RoomStore), shared by all the browser sessions,
# so they disappear if the server restarts.
import random
import threading
import time
import uuid
from dataclasses import dataclass, field

from flags_game.config import DEFAULT_DIFFICULTY, DIFFICULTIES, NUM_TURNS
from flags_game.rules import choose_grid_flags, choose_turn_flags, count_correct

ROOM_CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"  # no I and O, easy to confuse with 1 and 0
ROOM_CODE_LENGTH = 4
MIN_PLAYERS = 2
MAX_PLAYERS = 8
MAX_NAME_LENGTH = 16
PLAYER_TIMEOUT_S = 90  # a player not heard from for this long has left (and is not waited for)
ROOM_EXPIRY_S = 2 * 60 * 60  # rooms without activity for this long are deleted


class RoomError(Exception):
    """An action that is not allowed, with a message that can be shown to the player."""


@dataclass
class Player:
    id: str
    name: str
    last_seen: float
    turn_scores: list = field(default_factory=list)
    in_game: bool = True  # in the current lobby or game (False: still on the results of the previous game)

    @property
    def total(self):
        return sum(self.turn_scores)


@dataclass
class Room:
    code: str
    host_id: str
    difficulty: str = DEFAULT_DIFFICULTY  # chosen by who creates the room, the same for everybody
    time_limit: int | None = None  # timed mode: seconds to choose in the grid (None = no timed mode)
    first_answer_rule: bool = False  # timed mode: after the first answer, the others have FIRST_ANSWER_TIME_S
    first_submit_time: float | None = None  # when the first player submitted in the current turn
    state: str = "lobby"  # "lobby", "playing" or "finished"
    players: dict = field(default_factory=dict)  # player id -> Player, in order of arrival
    turn: int = 0
    previous_flags: list = field(default_factory=list)
    turn_flags: list = field(default_factory=list)
    grid_flags: list = field(default_factory=list)
    flags_to_find: set = field(default_factory=set)
    submitted: dict = field(default_factory=dict)  # player id -> score of the current turn
    last_activity: float = field(default_factory=time.time)


# what a player's screen needs to know about a room, copied so it can be read without the lock
@dataclass(frozen=True)
class PlayerView:
    id: str
    name: str
    is_host: bool
    is_active: bool
    has_submitted: bool
    turn_score: int | None  # score of the current turn, None if not submitted yet
    turn_scores: tuple
    total: int


@dataclass(frozen=True)
class RoomView:
    code: str
    difficulty: str
    time_limit: int | None
    first_answer_rule: bool
    seconds_since_first_answer: float | None  # None if nobody has submitted in this turn yet
    state: str
    turn: int
    turn_flags: tuple
    grid_flags: tuple
    flags_to_find: frozenset
    players: tuple  # PlayerView of the players in the lobby or in the game, in order of arrival
    host_id: str

    @property
    def active_players(self):
        return [p for p in self.players if p.is_active]

    @property
    def can_start(self):
        return self.state == "lobby" and len(self.active_players) >= MIN_PLAYERS

    # every player still in the game has submitted the current turn
    @property
    def turn_complete(self):
        return self.state == "playing" and all(p.has_submitted for p in self.active_players)

    @property
    def is_last_turn(self):
        return self.turn >= NUM_TURNS

    # players sorted by total score (best first)
    def ranking(self):
        return sorted(self.players, key=lambda p: -p.total)

    def player(self, player_id):
        return next((p for p in self.players if p.id == player_id), None)


class RoomStore:
    def __init__(self):
        self._rooms = {}
        self._lock = threading.Lock()

    # ---------- helpers (called with the lock held) ----------

    def _new_code(self):
        while True:
            code = "".join(random.choices(ROOM_CODE_LETTERS, k=ROOM_CODE_LENGTH))
            if code not in self._rooms:
                return code

    def _delete_old_rooms(self):
        now = time.time()
        for code in [c for c, room in self._rooms.items() if now - room.last_activity > ROOM_EXPIRY_S]:
            del self._rooms[code]

    def _get_room(self, code):
        room = self._rooms.get(code.strip().upper())
        if room is None:
            raise RoomError("Room not found. Check the code.")
        return room

    def _is_active(self, player, now):
        return now - player.last_seen < PLAYER_TIMEOUT_S

    # connected players in the lobby or in the game
    def _active_in_game(self, room, now):
        return [p for p in room.players.values() if p.in_game and self._is_active(p, now)]

    # the host stays the host while connected (also while still on the results of the previous game);
    # if the host has left, one of the players in the lobby or in the game, at random, becomes the host
    def _update_host(self, room, now):
        host = room.players.get(room.host_id)
        if host is None or not self._is_active(host, now):
            candidates = self._active_in_game(room, now)
            if candidates:
                room.host_id = random.choice(candidates).id

    # a name not already used in the room (adding 2, 3, ... if needed)
    def _unique_name(self, room, name, player_id=None):
        name = " ".join(name.split())[:MAX_NAME_LENGTH]
        if not name:
            raise RoomError("Enter a nickname.")
        used = {p.name.lower() for p in room.players.values() if p.id != player_id}
        candidate, number = name, 2
        while candidate.lower() in used:
            candidate = f"{name[: MAX_NAME_LENGTH - 3]} {number}"
            number += 1
        return candidate

    def _add_player(self, room, name):
        player = Player(id=uuid.uuid4().hex, name=self._unique_name(room, name), last_seen=time.time())
        room.players[player.id] = player
        return player.id

    def _start_turn(self, room):
        room.first_submit_time = None
        difficulty = DIFFICULTIES[room.difficulty]
        room.previous_flags += room.turn_flags
        room.turn += 1
        room.turn_flags = choose_turn_flags(room.previous_flags, difficulty)
        room.grid_flags, room.flags_to_find = choose_grid_flags(room.turn_flags, room.previous_flags, difficulty)
        room.submitted = {}

    # a finished room goes back to the lobby for a new game: same code, same host,
    # nobody in the lobby yet (players come back one by one, with "play again")
    def _reset_for_new_game(self, room):
        room.state = "lobby"
        room.turn = 0
        room.previous_flags = []
        room.turn_flags = []
        room.grid_flags = []
        room.flags_to_find = set()
        room.submitted = {}
        for player in room.players.values():
            player.in_game = False
            player.turn_scores = []

    # checks before entering the lobby; a finished room is reset for a new game
    def _open_lobby(self, room, now):
        if room.state == "playing":
            raise RoomError("This game has already started.")
        if room.state == "finished":
            self._reset_for_new_game(room)
        if len(self._active_in_game(room, now)) >= MAX_PLAYERS:
            raise RoomError(f"This room is full ({MAX_PLAYERS} players).")

    def _check_host(self, room, player_id):
        self._update_host(room, time.time())
        if room.host_id != player_id:
            raise RoomError("Only the host can do this.")

    # ---------- actions ----------

    # create a room with this player as host; returns (room code, player id)
    def create_room(self, name, difficulty=DEFAULT_DIFFICULTY, time_limit=None, first_answer_rule=False):
        with self._lock:
            self._delete_old_rooms()
            room = Room(
                code=self._new_code(),
                host_id="",
                difficulty=difficulty,
                time_limit=time_limit,
                first_answer_rule=bool(time_limit) and first_answer_rule,
            )
            self._unique_name(room, name)  # checks that the name is not empty
            room.host_id = self._add_player(room, name)
            self._rooms[room.code] = room
            return room.code, room.host_id

    # join a room that is in the lobby (or has finished a game); returns (room code, player id)
    def join_room(self, code, name):
        with self._lock:
            room = self._get_room(code)
            now = time.time()
            self._open_lobby(room, now)
            player_id = self._add_player(room, name)
            room.last_activity = now
            return room.code, player_id

    # "play again": a player of the previous game comes back to the lobby of the same room
    # (keeping the same player, so the host stays the host); returns (room code, player id)
    def rejoin(self, code, player_id, name):
        with self._lock:
            room = self._get_room(code)
            now = time.time()
            player = room.players.get(player_id)
            if player is None:  # this player had already left: join as a new player
                self._open_lobby(room, now)
                return room.code, self._add_player(room, name)
            if player.in_game and room.state == "lobby":
                return room.code, player_id  # already in the lobby
            self._open_lobby(room, now)
            player.name = self._unique_name(room, name, player_id)
            player.in_game = True
            player.turn_scores = []
            player.last_seen = now
            room.last_activity = now
            return room.code, player_id

    def leave(self, code, player_id):
        with self._lock:
            room = self._rooms.get(code)
            if room is None or player_id not in room.players:
                return
            if room.state == "playing" and room.players[player_id].in_game:
                room.players[player_id].last_seen = 0  # counts as gone, but stays in the standings
            else:
                del room.players[player_id]
            now = time.time()
            if not any(self._is_active(p, now) for p in room.players.values()):
                del self._rooms[code]
            else:
                self._update_host(room, now)

    # the player is still connected
    def heartbeat(self, code, player_id):
        with self._lock:
            room = self._rooms.get(code)
            if room is not None and player_id in room.players:
                room.players[player_id].last_seen = time.time()
                room.last_activity = time.time()

    # a copy of the room, to show it; None if the room doesn't exist anymore
    def view(self, code):
        with self._lock:
            room = self._rooms.get(code)
            if room is None:
                return None
            now = time.time()
            self._update_host(room, now)
            players = tuple(
                PlayerView(
                    id=p.id,
                    name=p.name,
                    is_host=p.id == room.host_id,
                    is_active=self._is_active(p, now),
                    has_submitted=p.id in room.submitted,
                    turn_score=room.submitted.get(p.id),
                    turn_scores=tuple(p.turn_scores),
                    total=p.total,
                )
                for p in room.players.values()
                if p.in_game
            )
            return RoomView(
                code=room.code,
                difficulty=room.difficulty,
                time_limit=room.time_limit,
                first_answer_rule=room.first_answer_rule,
                seconds_since_first_answer=None if room.first_submit_time is None else now - room.first_submit_time,
                state=room.state,
                turn=room.turn,
                turn_flags=tuple(room.turn_flags),
                grid_flags=tuple(room.grid_flags),
                flags_to_find=frozenset(room.flags_to_find),
                players=players,
                host_id=room.host_id,
            )

    # the host starts the game (at least MIN_PLAYERS connected)
    def start_game(self, code, player_id):
        with self._lock:
            room = self._get_room(code)
            self._check_host(room, player_id)
            now = time.time()
            if room.state != "lobby":
                return
            if len(self._active_in_game(room, now)) < MIN_PLAYERS:
                raise RoomError(f"At least {MIN_PLAYERS} players are needed.")
            # players who didn't come back from the previous game are not part of this one
            for left_id in [p.id for p in room.players.values() if not p.in_game]:
                del room.players[left_id]
            room.state = "playing"
            self._start_turn(room)
            room.last_activity = now

    # a player submits the selected flags of the current turn; returns the score of the turn
    def submit(self, code, player_id, turn, selected_flags):
        with self._lock:
            room = self._get_room(code)
            player = room.players.get(player_id)
            if room.state != "playing" or turn != room.turn or player is None or not player.in_game:
                raise RoomError("This turn is over.")
            if player_id not in room.submitted:
                score = count_correct(selected_flags, room.flags_to_find)
                room.submitted[player_id] = score
                if room.first_submit_time is None:
                    room.first_submit_time = time.time()
                room.players[player_id].turn_scores.append(score)
            room.last_activity = time.time()
            return room.submitted[player_id]

    # the host goes on when everybody still connected has submitted: next turn, or the end of the game
    def next_turn(self, code, player_id):
        with self._lock:
            room = self._get_room(code)
            self._check_host(room, player_id)
            now = time.time()
            if room.state != "playing":
                return
            if not all(p.id in room.submitted for p in self._active_in_game(room, now)):
                raise RoomError("Some players are still choosing.")
            # who left without submitting gets 0 for this turn, so everybody has one score per turn
            for p in room.players.values():
                if p.in_game and p.id not in room.submitted:
                    p.turn_scores.append(0)
            if room.turn >= NUM_TURNS:
                room.state = "finished"
            else:
                self._start_turn(room)
            room.last_activity = now
