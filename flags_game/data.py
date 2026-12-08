# loads the data used by the game: list of countries, small copies of the flags, hashes and color grids.
# everything is saved in data/ (and assets/flags_small/) the first time and then simply loaded.
import json

import imagehash
import requests
from PIL import Image

from flags_game.config import (
    COLOR_GRID_SIZE,
    COUNTRIES_FILE,
    DATA_DIR,
    FLAGS_DIR,
    GRIDS_FILE,
    HASHES_FILE,
    SMALL_FLAG_SIZE,
    SMALL_FLAGS_DIR,
)

# variants of each flag used to make mirrored flags count as similar:
# original, horizontal mirror, vertical mirror, both mirrors (180° rotation)
TRANSFORMATIONS = [
    None,
    Image.Transpose.FLIP_LEFT_RIGHT,
    Image.Transpose.FLIP_TOP_BOTTOM,
    Image.Transpose.ROTATE_180,
]


# open a flag image and return its rgb variants (original first)
# transparent areas are filled with white, so they don't turn black when converting to rgb
def load_rgb_variants(country):
    with Image.open(FLAGS_DIR / f"{country}.png") as img:
        rgba_img = img.convert("RGBA")
    background = Image.new("RGBA", rgba_img.size, (255, 255, 255, 255))
    rgb_img = Image.alpha_composite(background, rgba_img).convert("RGB")
    return [rgb_img if t is None else rgb_img.transpose(t) for t in TRANSFORMATIONS]


# names of the countries (e.g. {"it": "Italy"}), downloaded from flagcdn the first time;
# only the countries with an image in assets/flags are kept
def load_countries():
    if COUNTRIES_FILE.exists():
        with open(COUNTRIES_FILE, "r", encoding="utf-8") as f:
            all_countries = json.load(f)
    else:
        all_countries = requests.get("https://flagcdn.com/en/codes.json", timeout=30).json()
        all_countries = {code: name for code, name in all_countries.items() if "-" not in code}
        DATA_DIR.mkdir(exist_ok=True)
        with open(COUNTRIES_FILE, "w", encoding="utf-8") as f:
            json.dump(all_countries, f, ensure_ascii=False, indent=2)
    return {code: name for code, name in all_countries.items() if (FLAGS_DIR / f"{code}.png").exists()}


# create the small copies of the flags that are missing
def create_small_flags(countries):
    SMALL_FLAGS_DIR.mkdir(parents=True, exist_ok=True)
    for c in countries:
        small_path = SMALL_FLAGS_DIR / f"{c}.png"
        if not small_path.exists():
            with Image.open(FLAGS_DIR / f"{c}.png") as img:
                img.convert("RGBA").resize(SMALL_FLAG_SIZE, Image.LANCZOS).save(small_path)


# perceptual hash of each rgb channel for every variant: {country: [(hash_r, hash_g, hash_b) for each variant]}
# (computed again if some country is missing in the saved file)
def load_hashes(countries):
    if HASHES_FILE.exists():
        with open(HASHES_FILE, "r", encoding="utf-8") as f:
            saved = json.load(f)
        if all(c in saved for c in countries):
            return {
                flag: [tuple(imagehash.hex_to_hash(h) for h in variant) for variant in variants]
                for flag, variants in saved.items()
                if flag in countries
            }

    flag_hashes = {
        c: [tuple(imagehash.phash(channel) for channel in variant.split()) for variant in load_rgb_variants(c)]
        for c in countries
    }
    DATA_DIR.mkdir(exist_ok=True)
    with open(HASHES_FILE, "w", encoding="utf-8") as f:
        json.dump(
            {flag: [[str(h) for h in variant] for variant in variants] for flag, variants in flag_hashes.items()},
            f,
            indent=2,
        )
    return flag_hashes


# tiny color grid of every variant: {country: [list of rgb values for each variant]}
# (computed again if some country is missing in the saved file)
def load_grids(countries):
    if GRIDS_FILE.exists():
        with open(GRIDS_FILE, "r", encoding="utf-8") as f:
            saved = json.load(f)
        if all(c in saved for c in countries):
            return {flag: grids for flag, grids in saved.items() if flag in countries}

    flag_grids = {
        c: [list(variant.resize(COLOR_GRID_SIZE, resample=Image.BOX).tobytes()) for variant in load_rgb_variants(c)]
        for c in countries
    }
    DATA_DIR.mkdir(exist_ok=True)
    with open(GRIDS_FILE, "w", encoding="utf-8") as f:
        json.dump(flag_grids, f)
    return flag_grids


countries = load_countries()
create_small_flags(countries)
flag_hashes = load_hashes(countries)
flag_grids = load_grids(countries)
