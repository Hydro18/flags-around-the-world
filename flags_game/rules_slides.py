# the "How to play" slides: title, short text and illustration of each rule.
# illustrations are designed in a 760x300 canvas and scaled by `scale` (1.0 = 100% screen scaling)
import random

from PIL import Image, ImageDraw

from flags_game.config import (
    ACCENT_COLOR,
    BG_COLOR,
    CORRECT_COLOR,
    DEFAULT_DIFFICULTY,
    DIFFICULTIES,
    DISPLAY_TIME_MS,
    MISSED_COLOR,
    NUM_TURNS,
    PANEL_COLOR,
    TEXT_COLOR,
    WRONG_COLOR,
)
from flags_game.data import countries
from flags_game.graphics import add_border, add_symbol, get_font, load_flag_image, make_nav_icon

VISUAL_SIZE = (760, 300)


# the same example is used in all the slides (a turn of the default difficulty): the sequence of rule 1
# is the one of rule 2, and the results of rule 3 are flags of the grid of rule 2
def make_example():
    rng = random.Random(7)  # always the same example
    difficulty = DIFFICULTIES[DEFAULT_DIFFICULTY]
    sequence = ["it", "jp", "br", "ca", "se", "kr", "mx", "gr", "za", "in", "ar", "tr"][: difficulty.num_flags]
    to_find = rng.sample(sequence, difficulty.num_to_find)
    others = rng.sample(
        sorted(code for code in countries if code not in sequence), difficulty.num_grid_flags - difficulty.num_to_find
    )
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


# rule 1: a sequence of flags, each shown for DISPLAY_TIME_MS; below, for each difficulty,
# how many flags the sequence has and how many times it is shown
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
    column_width = 740 / len(DIFFICULTIES)
    for i, difficulty in enumerate(DIFFICULTIES.values()):
        x = 10 + column_width * (i + 0.5)
        canvas.text(difficulty.name.upper(), x, 182, 15, TEXT_COLOR)
        canvas.text(f"{difficulty.num_flags} flags", x, 218, 22, TEXT_COLOR)
        canvas.text(f"× {difficulty.laps}", x, 260, 34, ACCENT_COLOR)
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
# "Easy, Medium and Hard": names of the difficulties that share the same value
def _names(names):
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _by_value(value_of):
    groups = {}
    for difficulty in DIFFICULTIES.values():
        groups.setdefault(value_of(difficulty), []).append(difficulty.name)
    return groups


_seconds = f"{DISPLAY_TIME_MS / 1000:g} second" + ("" if DISPLAY_TIME_MS == 1000 else "s")
_find_text = ", ".join(
    f"{to_find} of {grid} on {_names(names)}"
    for (to_find, grid), names in _by_value(lambda d: (d.num_to_find, d.num_grid_flags)).items()
)
# "15 points on Easy, Medium and Hard, 21 on Expert, 30 on Master"
_score_text = ", ".join(
    f"{score}{' points' if i == 0 else ''} on {_names(names)}"
    for i, (score, names) in enumerate(_by_value(lambda d: d.max_score).items())
)

RULES = [
    (
        "Memorize",
        f"Flags appear one at a time, {_seconds} each, always in the same order. "
        "How many flags, and how many times the sequence is shown, depend on the difficulty.",
        draw_rule_memorize,
    ),
    (
        "Find",
        f"In the grid, find the flags that were in the sequence: {_find_text}.",
        draw_rule_find,
    ),
    (
        "Score",
        f"1 point for each flag found. {NUM_TURNS} turns, up to {_score_text}.",
        draw_rule_score,
    ),
]
