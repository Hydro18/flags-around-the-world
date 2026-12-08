# settings shared by the desktop and the web version: paths, game rules and colors
from dataclasses import dataclass
from pathlib import Path

# ---------- paths (absolute, so the game works from any folder) ----------
ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "assets"
FLAGS_DIR = ASSETS_DIR / "flags"  # 4:3 png from github.com/lipis/flag-icons (MIT license)
# smaller copies, much faster to open; in static/ so the web version can serve them as files
# (the browser downloads each one once and then keeps it)
SMALL_FLAGS_DIR = ROOT_DIR / "static" / "flags_small"
FONT_PATH = ASSETS_DIR / "fonts" / "DejaVuSans-Bold.ttf"
DATA_DIR = ROOT_DIR / "data"
COUNTRIES_FILE = DATA_DIR / "countries.json"
HASHES_FILE = DATA_DIR / "flag_hashes.json"
GRIDS_FILE = DATA_DIR / "flag_grids.json"

SMALL_FLAG_SIZE = (320, 240)
COLOR_GRID_SIZE = (6, 4)  # size of the color grid used to compare flags

# ---------- game rules ----------
NUM_TURNS = 3


# what changes with the difficulty
@dataclass(frozen=True)
class Difficulty:
    name: str
    num_flags: int  # flags to memorize in each turn
    laps: int  # how many times the flags of a turn are shown (always in the same order)
    num_to_find: int  # flags of the turn hidden in the grid
    grid_columns: int
    grid_rows: int

    @property
    def num_grid_flags(self):
        return self.grid_columns * self.grid_rows

    @property
    def max_score(self):
        return NUM_TURNS * self.num_to_find


# from the easiest to the hardest: the first three change how many times the sequence is shown,
# the last two make the sequence longer (and the grid bigger)
DIFFICULTIES = {
    d.name: d
    for d in [
        Difficulty("Easy", num_flags=10, laps=3, num_to_find=5, grid_columns=5, grid_rows=5),
        Difficulty("Medium", num_flags=10, laps=2, num_to_find=5, grid_columns=5, grid_rows=5),
        Difficulty("Hard", num_flags=10, laps=1, num_to_find=5, grid_columns=5, grid_rows=5),
        Difficulty("Expert", num_flags=15, laps=2, num_to_find=7, grid_columns=6, grid_rows=5),
        Difficulty("Master", num_flags=20, laps=1, num_to_find=10, grid_columns=6, grid_rows=6),
    ]
}
DEFAULT_DIFFICULTY = "Easy"

# timed mode (optional): seconds to choose the flags in the grid; when the time is over,
# the flags selected so far are submitted
MIN_TIME_LIMIT_S = 10
MAX_TIME_LIMIT_S = 60
DEFAULT_TIME_LIMIT_S = 30
# optional rule of the timed mode, in multiplayer: when the first player submits,
# the others have at most this many seconds left
FIRST_ANSWER_TIME_S = 10
DISPLAY_TIME_MS = 1000  # how long each flag stays on screen
TURN_COUNTDOWN = 3  # countdown under "Turn X of 3" before the flags
GRID_COUNTDOWN = 5  # countdown between the last flag and the grid
COUNTDOWN_STEP_MS = 1000

PREVIOUS_FLAGS_IN_GRID = 2  # flags of previous turns put in the grid on purpose, to make it harder
SIMILAR_PER_FLAG = 2  # distractors similar to each flag to find (the others are random)
SIMILAR_POOL = 6  # similar distractors are picked at random among the closest SIMILAR_POOL flags
# flags closer than this (without mirroring) look the same: e.g. France and its territories
IDENTICAL_THRESHOLD = 0.03

# ---------- colors: dark theme with bright orange details ----------
BG_COLOR = "#121212"
PANEL_COLOR = "#1c1c1c"
TEXT_COLOR = "#e6e6e6"
ACCENT_COLOR = "#ff7a00"
ACCENT_HOVER_COLOR = "#ff9a3d"
BUTTON_TEXT_COLOR = "#121212"
DISABLED_BG_COLOR = "#3a3a3a"
DISABLED_TEXT_COLOR = "#777777"
CELL_BORDER_COLOR = "#2a2a2a"  # border of flags not selected, so every cell is visible
INACTIVE_DOT_COLOR = "#3a3a3a"
CORRECT_COLOR = "#2ecc71"
WRONG_COLOR = "#e74c3c"
MISSED_COLOR = "#f1c40f"
SYMBOL_OUTLINE_COLOR = "#ffffff"
SYMBOL_EDGE_COLOR = "#000000"
