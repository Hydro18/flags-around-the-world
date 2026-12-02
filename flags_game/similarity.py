# how similar two flags are: perceptual hash of each rgb channel + tiny color grid,
# also comparing mirrored versions, so that e.g. Ireland and Côte d'Ivoire count as similar
from flags_game.config import IDENTICAL_THRESHOLD
from flags_game.data import countries, flag_grids, flag_hashes


# normalized hamming distance between two sets of rgb channel hashes (0 = identical, 1 = completely different)
def compute_hamming_distance(hashes1, hashes2):
    max_distance = sum(h.hash.size for h in hashes1)
    return sum(h1 - h2 for h1, h2 in zip(hashes1, hashes2)) / max_distance


# normalized distance between two color grids (0 = identical, 1 = completely different)
def compute_grid_distance(grid1, grid2):
    return sum(abs(a - b) for a, b in zip(grid1, grid2)) / (len(grid1) * 255)


# distance between two flags as a weighted sum of hamming distance and grid distance,
# comparing the original of the first flag with every variant of the second and keeping the minimum
# (with allow_mirrors=False only the originals are compared); 0 = identical, 1 = completely different
def compute_distance(country1, country2, hamming_weight=0.5, allow_mirrors=True):
    hashes1 = flag_hashes[country1][0]
    grid1 = flag_grids[country1][0]
    num_variants = len(flag_hashes[country2]) if allow_mirrors else 1
    return min(
        hamming_weight * compute_hamming_distance(hashes1, hashes2)
        + (1 - hamming_weight) * compute_grid_distance(grid1, grid2)
        for hashes2, grid2 in zip(flag_hashes[country2][:num_variants], flag_grids[country2][:num_variants])
    )


# the n flags closest to a given country, as (country, distance) sorted by distance
def find_closest_flags(country, n=10):
    distances = [(other, compute_distance(country, other)) for other in countries if other != country]
    return sorted(distances, key=lambda item: item[1])[:n]


# True if two flags look the same (e.g. France and Saint Martin); mirrors are not considered,
# otherwise Ireland and Côte d'Ivoire would count as identical
def are_identical(country1, country2):
    return compute_distance(country1, country2, allow_mirrors=False) < IDENTICAL_THRESHOLD
