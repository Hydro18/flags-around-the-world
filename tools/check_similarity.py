# quick check of the flag similarity: run from the project folder with
#   python -m tools.check_similarity
from flags_game.data import countries
from flags_game.similarity import compute_distance, find_closest_flags

TEST_PAIRS = [
    ("it", "ie"),  # same layout, red vs orange
    ("it", "ci"),  # mirrored, red vs orange
    ("ie", "ci"),  # horizontal mirror
    ("id", "pl"),  # vertical mirror
    ("ro", "td"),  # almost identical
    ("ru", "nl"),  # same colors, different order
    ("fr", "nl"),  # vertical vs horizontal stripes
    ("it", "jp"),  # very different
]
TEST_COUNTRIES = ["it", "ie", "id", "ro", "fr", "jp"]

for c1, c2 in TEST_PAIRS:
    print(f"{countries[c1]} - {countries[c2]}: {compute_distance(c1, c2):.3f}")

for c in TEST_COUNTRIES:
    print(f"\nClosest flags to {countries[c]}:")
    for other, distance in find_closest_flags(c):
        print(f"  {countries[other]}: {distance:.3f}")
