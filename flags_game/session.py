# state of a game, independent from the interface: turns, flags, selection and scores
from flags_game.config import DEFAULT_DIFFICULTY, DIFFICULTY_LAPS, NUM_TO_FIND, NUM_TURNS
from flags_game.rules import choose_grid_flags, choose_turn_flags, count_correct


class GameSession:
    def __init__(self, difficulty=DEFAULT_DIFFICULTY):
        self.difficulty = difficulty
        self.turn = 0
        self.total_score = 0
        self.turn_scores = []  # score of each finished turn
        self.previous_flags = []  # flags shown in the previous turns
        self._reset_turn()

    def _reset_turn(self):
        self.turn_flags = []  # flags to memorize in this turn
        self.grid_flags = []  # flags in the final grid, in display order
        self.flags_to_find = set()  # flags in the grid that were shown in this turn
        self.selected_flags = set()
        self.checked = False  # True after the answer has been submitted
        self.turn_score = 0

    # how many times the flags of each turn are shown
    @property
    def laps(self):
        return DIFFICULTY_LAPS[self.difficulty]

    @property
    def is_last_turn(self):
        return self.turn >= NUM_TURNS

    @property
    def max_score(self):
        return NUM_TURNS * NUM_TO_FIND

    # start the next turn: choose its flags to memorize and its grid
    def start_next_turn(self):
        self.previous_flags += self.turn_flags
        self.turn += 1
        self._reset_turn()
        self.turn_flags = choose_turn_flags(self.previous_flags)
        self.grid_flags, self.flags_to_find = choose_grid_flags(self.turn_flags, self.previous_flags)

    # use a turn chosen elsewhere (in multiplayer, the same turn for all the players of a room)
    def load_turn(self, turn, turn_flags, grid_flags, flags_to_find):
        self.turn = turn
        self._reset_turn()
        self.turn_flags = list(turn_flags)
        self.grid_flags = list(grid_flags)
        self.flags_to_find = set(flags_to_find)

    # select or deselect a grid flag (at most NUM_TO_FIND); returns True if something changed
    def toggle(self, code):
        if self.checked:
            return False
        if code in self.selected_flags:
            self.selected_flags.remove(code)
            return True
        if len(self.selected_flags) < NUM_TO_FIND:
            self.selected_flags.add(code)
            return True
        return False

    @property
    def can_submit(self):
        return not self.checked and len(self.selected_flags) == NUM_TO_FIND

    # check the answer and update the scores
    def submit(self):
        self.checked = True
        self.turn_score = count_correct(self.selected_flags, self.flags_to_find)
        self.total_score += self.turn_score
        self.turn_scores.append(self.turn_score)

    # result of a grid flag after submitting: "correct" (found), "wrong" (selected but not shown),
    # "missed" (shown but not selected) or None
    def result_of(self, code):
        if code in self.flags_to_find and code in self.selected_flags:
            return "correct"
        if code in self.selected_flags:
            return "wrong"
        if code in self.flags_to_find:
            return "missed"
        return None
