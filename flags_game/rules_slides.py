# the "How to play" slides: title, short text and illustration of each rule.
# illustrations are designed in a 760x300 canvas and scaled by `scale` (1.0 = 100% screen scaling)
import random

from PIL import Image, ImageDraw

from flags_game.config import (
    ACCENT_COLOR,
    BG_COLOR,
    CORRECT_COLOR,
    DIFFICULTY_LAPS,
    DISPLAY_TIME_MS,
    MISSED_COLOR,
    NUM_FLAGS_PER_TURN,
    NUM_GRID_FLAGS,
    NUM_TO_FIND,
    NUM_TURNS,
    PANEL_COLOR,
    TEXT_COLOR,
    WRONG_COLOR,
)
from flags_game.data import countries
from flags_game.graphics import add_border, add_symbol, get_font, load_flag_image, make_nav_icon

VISUAL_SIZE = (760, 300)


# the same example is used in all the slides: the sequence of rule 1 is the one of rule 2,
# and the results of rule 3 are flags of the grid of rule 2
def make_example():
    rng = random.Random(7)  # always the same example
    sequence = ["it", "jp", "br", "ca", "se", "kr", "mx", "gr", "za", "in", "ar", "tr"][:NUM_FLAGS_PER_TURN]
    to_find = rng.sample(sequence, NUM_TO_FIND)
    others = rng.sample(sorted(code for code in countries if code not in sequence), NUM_GRID_FLAGS - NUM_TO_FIND)
    grid = to_find + others
    rng.shuffle(grid)
    found, missed, wrong = to_find[0], to_find[1], others[0]
    return {
        "sequence": sequence,
        "grid": grid,
        # the player's selection in rule 2: all the flags to find except the missed one, plus a wrong pick
        "selected": [code for code in to_find if code != missed] + [wrong],
        # (flag, result) shown in rule 3: one found, one wrong pick, one missed
        "results": [(found, "correct"), (wrong, "wrong"), (missed, "missed")],
    }


EXAMPLE = make_example()


# helper to draw on a canvas of VISUAL_SIZE, with coordinates designed for scale 1.0
class Canvas:
    def __init__(self, scale):
        self.scale = scale
        self.img = Image.new("RGBA", (self.px(VISUAL_SIZE[0]), self.px(VISUAL_SIZE[1])), BG_COLOR)
        self.draw = ImageDraw.Draw(self.img)

    def px(self, value):
        return round(value * self.scale)

    def panel(self, x1, y1, x2, y2):
        self.draw.rounded_rectangle([self.px(x1), self.px(y1), self.px(x2), self.px(y2)], radius=self.px(12), fill=PANEL_COLOR)

    # draw a flag centered at (x, y), optionally with a colored border and a result symbol
    def flag(self, code, size, x, y, border_color=None, symbol=None):
        img = load_flag_image(code, (self.px(size[0]), self.px(size[1])))
        if symbol:
            img = add_symbol(img, symbol, self.px(size[1] * 0.75))
        if border_color:
            img = add_border(img, border_color, self.px(5))
        self.img.alpha_composite(img, (self.px(x) - img.width // 2, self.px(y) - img.height // 2))

    def text(self, text, x, y, size, color):
        self.draw.text((self.px(x), self.px(y)), text, font=get_font(self.px(size)), fill=color, anchor="mm")

    def icon(self, kind, color, size, x, y):
        icon = make_nav_icon(kind, color, self.px(size))
        self.img.alpha_composite(icon, (self.px(x) - icon.width // 2, self.px(y) - icon.height // 2))


# rule 1: the whole sequence of flags, each shown for DISPLAY_TIME_MS, repeated 3, 2 or 1 times
# depending on the difficulty
def draw_rule_memorize(scale=1.0):
    canvas = Canvas(scale)
    canvas.panel(20, 40, 740, 150)  # the sequence on a lighter panel, so it reads as one block repeated
    codes = EXAMPLE["sequence"]
    step = 700 / len(codes)
    seconds = f"{DISPLAY_TIME_MS / 1000:g}s"
    for i, code in enumerate(codes):
        x = 30 + step * (i + 0.5)
        canvas.flag(code, (56, 42), x, 82)
        canvas.text(seconds, x, 126, 15, TEXT_COLOR)
    # how many times the sequence is shown at each difficulty
    column_width = 220
    first_x = 380 - column_width * (len(DIFFICULTY_LAPS) - 1) / 2
    for i, (difficulty, laps) in enumerate(DIFFICULTY_LAPS.items()):
        x = first_x + i * column_width
        canvas.text(difficulty.upper(), x, 195, 17, TEXT_COLOR)
        canvas.text(f"× {laps}", x, 240, 44, ACCENT_COLOR)
    return canvas.img


# rule 2: the sequence of rule 1, then the grid with the player's selection (orange border)
def draw_rule_find(scale=1.0):
    canvas = Canvas(scale)
    canvas.panel(10, 92, 310, 208)  # the sequence on the same panel as in rule 1
    for i, code in enumerate(EXAMPLE["sequence"]):
        canvas.flag(code, (48, 36), 52 + (i % 5) * 54, 125 + (i // 5) * 50)
    canvas.icon("forward", TEXT_COLOR, 48, 360, 150)
    for i, code in enumerate(EXAMPLE["grid"]):
        border = ACCENT_COLOR if code in EXAMPLE["selected"] else None
        canvas.flag(code, (52, 39), 450 + (i % 5) * 64, 30 + (i // 5) * 60, border_color=border)
    return canvas.img


# rule 3: results and points, with flags of the grid of rule 2
def draw_rule_score(scale=1.0):
    canvas = Canvas(scale)
    colors_and_points = {"correct": (CORRECT_COLOR, "+1"), "wrong": (WRONG_COLOR, "0"), "missed": (MISSED_COLOR, "0")}
    for i, (code, kind) in enumerate(EXAMPLE["results"]):
        color, points = colors_and_points[kind]
        x = 160 + i * 220
        canvas.flag(code, (136, 102), x, 110, border_color=color, symbol=kind)
        canvas.text(points, x, 230, 34, color)
    return canvas.img


# (title, text, illustration) of each slide; numbers come from the game settings
_seconds = f"{DISPLAY_TIME_MS / 1000:g} second" + ("" if DISPLAY_TIME_MS == 1000 else "s")
_times = {1: "once", 2: "twice"}
_laps_text = ", ".join(f"{_times.get(laps, f'{laps} times')} on {name}" for name, laps in DIFFICULTY_LAPS.items())
RULES = [
    (
        "Memorize",
        f"{NUM_FLAGS_PER_TURN} flags, {_seconds} each, always in the same order. "
        f"The sequence is shown {_laps_text}.",
        draw_rule_memorize,
    ),
    (
        "Find",
        f"In a grid of {NUM_GRID_FLAGS} flags, find the {NUM_TO_FIND} that were in the sequence.",
        draw_rule_find,
    ),
    (
        "Score",
        f"1 point for each flag found. {NUM_TURNS} turns, {NUM_TURNS * NUM_TO_FIND} points max.",
        draw_rule_score,
    ),
]
