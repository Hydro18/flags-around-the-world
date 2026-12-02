# images drawn with Pillow, shared by both interfaces: flags, result symbols, icons.
# all sizes here are in real pixels (the interfaces convert them for the screen scaling)
from PIL import Image, ImageDraw, ImageFont

from flags_game.config import (
    ACCENT_COLOR,
    BG_COLOR,
    CORRECT_COLOR,
    FLAGS_DIR,
    FONT_PATH,
    MISSED_COLOR,
    SMALL_FLAG_SIZE,
    SMALL_FLAGS_DIR,
    SYMBOL_EDGE_COLOR,
    SYMBOL_OUTLINE_COLOR,
    TEXT_COLOR,
    WRONG_COLOR,
)


# load a flag resized to the given size; small flags are loaded from the small copies, which open much faster
# (reducing_gap makes big reductions much faster, with the same quality)
def load_flag_image(country, size):
    folder = SMALL_FLAGS_DIR if size[0] <= SMALL_FLAG_SIZE[0] else FLAGS_DIR
    with Image.open(folder / f"{country}.png") as img:
        rgba_img = img.convert("RGBA")
    return rgba_img.resize(size, Image.LANCZOS, reducing_gap=3.0)


# return a copy of an image with a colored border around it
def add_border(img, color, width):
    framed = Image.new("RGBA", (img.width + 2 * width, img.height + 2 * width), color)
    framed.alpha_composite(img, (width, width))
    return framed


# font for the text drawn inside images: Bahnschrift on Windows, otherwise the one in assets/fonts
def get_font(size):
    for font in ("bahnschrift.ttf", str(FONT_PATH)):
        try:
            return ImageFont.truetype(font, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


# draw a thick line through the given points, with rounded ends and corners
def draw_stroke(draw, points, color, width):
    draw.line(points, fill=color, width=width, joint="curve")
    for x, y in points:
        draw.ellipse([x - width / 2, y - width / 2, x + width / 2, y + width / 2], fill=color)


# draw a result symbol as a transparent square image: "correct" = green tick, "wrong" = red x,
# "missed" = yellow "!"; all with a thick white outline and a thin black edge
def make_symbol(kind, size):
    big = size * 4  # draw 4 times bigger and then shrink it, so the edges are smooth
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    def point(x, y):  # coordinates from 0 to 1 -> pixels
        return (x * big, y * big)

    if kind == "correct":
        strokes = [[point(0.18, 0.54), point(0.42, 0.78), point(0.84, 0.26)]]
        color = CORRECT_COLOR
    elif kind == "wrong":
        strokes = [[point(0.22, 0.22), point(0.78, 0.78)], [point(0.78, 0.22), point(0.22, 0.78)]]
        color = WRONG_COLOR
    else:
        strokes = [[point(0.5, 0.16), point(0.5, 0.52)], [point(0.5, 0.84)]]  # line and dot of the "!"
        color = MISSED_COLOR

    # from the widest to the thinnest: black edge, white outline, colored line
    for width, stroke_color in ((0.27, SYMBOL_EDGE_COLOR), (0.24, SYMBOL_OUTLINE_COLOR), (0.12, color)):
        for stroke in strokes:
            draw_stroke(draw, stroke, stroke_color, round(big * width))

    return img.resize((size, size), Image.LANCZOS)


# return a copy of a flag image with the result symbol drawn at its center
def add_symbol(flag_img, kind, symbol_size):
    symbol = make_symbol(kind, symbol_size)
    result = flag_img.copy()
    position = ((result.width - symbol.width) // 2, (result.height - symbol.height) // 2)
    result.alpha_composite(symbol, position)
    return result


# draw the app icon: an orange flag on a pole, on a dark rounded square
def make_app_icon(size):
    big = 256
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([0, 0, big - 1, big - 1], radius=56, fill=BG_COLOR)
    draw.rounded_rectangle([62, 38, 82, 222], radius=10, fill=TEXT_COLOR)  # pole
    draw.polygon(  # waving flag
        [(82, 46), (120, 36), (160, 56), (200, 44), (200, 132), (160, 144), (120, 124), (82, 134)],
        fill=ACCENT_COLOR,
    )
    return img.resize((size, size), Image.LANCZOS)


# draw a navigation icon ("back", "forward", "previous" or "next") in the given color
def make_nav_icon(kind, color, size):
    big = size * 4
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    def point(x, y):
        return (x * big, y * big)

    width = round(big * 0.09)
    if kind == "back":  # arrow pointing left
        draw_stroke(draw, [point(0.2, 0.5), point(0.82, 0.5)], color, width)
        draw_stroke(draw, [point(0.45, 0.25), point(0.2, 0.5), point(0.45, 0.75)], color, width)
    elif kind == "forward":  # arrow pointing right
        draw_stroke(draw, [point(0.18, 0.5), point(0.8, 0.5)], color, width)
        draw_stroke(draw, [point(0.55, 0.25), point(0.8, 0.5), point(0.55, 0.75)], color, width)
    elif kind == "previous":  # chevron <
        draw_stroke(draw, [point(0.64, 0.15), point(0.32, 0.5), point(0.64, 0.85)], color, width)
    else:  # chevron >
        draw_stroke(draw, [point(0.36, 0.15), point(0.68, 0.5), point(0.36, 0.85)], color, width)
    return img.resize((size, size), Image.LANCZOS)
