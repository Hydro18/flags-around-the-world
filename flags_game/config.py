# settings shared by the desktop and the web version: paths, game rules and colors
from pathlib import Path

# ---------- paths (absolute, so the game works from any folder) ----------
ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "assets"
FLAGS_DIR = ASSETS_DIR / "flags"  # 4:3 png from github.com/lipis/flag-icons (MIT license)
SMALL_FLAGS_DIR = ASSETS_DIR / "flags_small"  # smaller copies, much faster to open
FONT_PATH = ASSETS_DIR / "fonts" / "DejaVuSans-Bold.ttf"
DATA_DIR = ROOT_DIR / "data"
COUNTRIES_FILE = DATA_DIR / "countries.json"
HASHES_FILE = DATA_DIR / "flag_hashes.json"
GRIDS_FILE = DATA_DIR / "flag_grids.json"

SMALL_FLAG_SIZE = (320, 240)
COLOR_GRID_SIZE = (6, 4)  # size of the color grid used to compare flags

# ---------- game rules ----------
NUM_TURNS = 3
NUM_FLAGS_PER_TURN = 10  # flags to memorize in each turn
# difficulty -> how many times the flags of a turn are shown (always in the same order)
DIFFICULTY_LAPS = {"Easy": 3, "Medium": 2, "Hard": 1}
DEFAULT_DIFFICULTY = "Easy"
DISPLAY_TIME_MS = 1000  # how long each flag stays on screen
TURN_COUNTDOWN = 3  # countdown under "Turn X of 3" before the flags
GRID_COUNTDOWN = 5  # countdown between the last flag and the grid
COUNTDOWN_STEP_MS = 1000

NUM_GRID_FLAGS = 25  # flags in the final grid of each turn
NUM_TO_FIND = 5  # flags in the grid that were shown in the current turn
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
