# multiplayer rooms, independent from the interface.
# all the players of a room see the same flags; a turn ends when every player has submitted,
# then the host starts the next one. Rooms live in the memory of the server (RoomStore),
# shared by all the browser sessions, so they disappear if the server restarts.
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

    @property
    def total(self):
        return sum(self.turn_scores)


@dataclass
class Room:
    code: str
    host_id: str
    difficulty: str = DEFAULT_DIFFICULTY  # chosen by who creates the room, the same for everybody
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
    state: str
    turn: int
    turn_flags: tuple
    grid_flags: tuple
    flags_to_find: frozenset
    players: tuple  # PlayerView, in order of arrival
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

    # if the host has left, the first player still in the room becomes the host
    def _update_host(self, room, now):
        host = room.players.get(room.host_id)
        if host is None or not self._is_active(host, now):
            active = [p for p in room.players.values() if self._is_active(p, now)]
            if active:
                room.host_id = active[0].id

    # a name not already used in the room (adding 2, 3, ... if needed)
    def _unique_name(self, room, name):
        name = " ".join(name.split())[:MAX_NAME_LENGTH]
        if not name:
            raise RoomError("Enter a nickname.")
        used = {p.name.lower() for p in room.players.values()}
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
        difficulty = DIFFICULTIES[room.difficulty]
        room.previous_flags += room.turn_flags
        room.turn += 1
        room.turn_flags = choose_turn_flags(room.previous_flags, difficulty)
        room.grid_flags, room.flags_to_find = choose_grid_flags(room.turn_flags, room.previous_flags, difficulty)
        room.submitted = {}

    def _check_host(self, room, player_id):
        self._update_host(room, time.time())
        if room.host_id != player_id:
            raise RoomError("Only the host can do this.")

    # ---------- actions ----------

    # create a room with this player as host; returns (room code, player id)
    def create_room(self, name, difficulty=DEFAULT_DIFFICULTY):
        with self._lock:
            self._delete_old_rooms()
            room = Room(code=self._new_code(), host_id="", difficulty=difficulty)
            self._unique_name(room, name)  # checks that the name is not empty
            room.host_id = self._add_player(room, name)
            self._rooms[room.code] = room
            return room.code, room.host_id

    # join an existing room that has not started yet; returns (room code, player id)
    def join_room(self, code, name):
        with self._lock:
            room = self._get_room(code)
            now = time.time()
            if room.state != "lobby":
                raise RoomError("This game has already started.")
            if len([p for p in room.players.values() if self._is_active(p, now)]) >= MAX_PLAYERS:
                raise RoomError(f"This room is full ({MAX_PLAYERS} players).")
            player_id = self._add_player(room, name)
            room.last_activity = now
            return room.code, player_id

    def leave(self, code, player_id):
        with self._lock:
            room = self._rooms.get(code)
            if room is None or player_id not in room.players:
                return
            if room.state == "lobby":
                del room.players[player_id]  # nobody will look for this player in the results
            else:
                room.players[player_id].last_seen = 0  # counts as gone, but stays in the results
            if not any(self._is_active(p, time.time()) for p in room.players.values()):
                del self._rooms[code]
            else:
                self._update_host(room, time.time())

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
            )
            return RoomView(
                code=room.code,
                difficulty=room.difficulty,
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
            if len([p for p in room.players.values() if self._is_active(p, now)]) < MIN_PLAYERS:
                raise RoomError(f"At least {MIN_PLAYERS} players are needed.")
            room.state = "playing"
            self._start_turn(room)
            room.last_activity = now

    # a player submits the selected flags of the current turn; returns the score of the turn
    def submit(self, code, player_id, turn, selected_flags):
        with self._lock:
            room = self._get_room(code)
            if room.state != "playing" or turn != room.turn or player_id not in room.players:
                raise RoomError("This turn is over.")
            if player_id not in room.submitted:
                score = count_correct(selected_flags, room.flags_to_find)
                room.submitted[player_id] = score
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
            active = [p for p in room.players.values() if self._is_active(p, now)]
            if not all(p.id in room.submitted for p in active):
                raise RoomError("Some players are still choosing.")
            # who left without submitting gets 0 for this turn, so everybody has one score per turn
            for p in room.players.values():
                if p.id not in room.submitted:
                    p.turn_scores.append(0)
            if room.turn >= NUM_TURNS:
                room.state = "finished"
            else:
                self._start_turn(room)
            room.last_activity = now
