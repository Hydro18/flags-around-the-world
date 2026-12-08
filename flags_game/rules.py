# rules to choose the flags of each turn and to compute the score
import random

from flags_game.config import PREVIOUS_FLAGS_IN_GRID, SIMILAR_PER_FLAG, SIMILAR_POOL
from flags_game.data import countries
from flags_game.similarity import are_identical, find_closest_flags


# choose the flags to memorize in a turn (as many as the difficulty says):
# never flags of previous turns, and never two identical flags
def choose_turn_flags(previous_flags, difficulty):
    candidates = [code for code in countries if code not in previous_flags]
    random.shuffle(candidates)
    turn_flags = []
    for code in candidates:
        if not any(are_identical(code, chosen) for chosen in turn_flags):
            turn_flags.append(code)
            if len(turn_flags) == difficulty.num_flags:
                break
    return turn_flags


# choose the grid flags of a turn: difficulty.num_to_find among the ones shown in this turn, some flags of previous
# turns, some flags similar to the ones to find and the rest random.
# distractors are never flags shown in this turn, nor flags identical to them, so the answer is never ambiguous.
# returns the grid flags in display order and the set of flags to find
def choose_grid_flags(turn_flags, previous_flags, difficulty):
    flags_to_find = random.sample(turn_flags, difficulty.num_to_find)
    excluded = {code for code in countries if any(code == shown or are_identical(code, shown) for shown in turn_flags)}
    distractors = []

    # flags of previous turns: they look familiar, but they are wrong answers
    old_flags = [code for code in previous_flags if code not in excluded]
    distractors += random.sample(old_flags, min(PREVIOUS_FLAGS_IN_GRID, len(old_flags)))

    # flags similar to the ones to find
    for code in flags_to_find:
        closest = find_closest_flags(code, n=len(countries))
        candidates = [other for other, _ in closest if other not in excluded and other not in distractors]
        candidates = candidates[:SIMILAR_POOL]
        distractors += random.sample(candidates, min(SIMILAR_PER_FLAG, len(candidates)))

    # random flags to fill the grid
    remaining = [code for code in countries if code not in excluded and code not in distractors]
    distractors += random.sample(remaining, difficulty.num_grid_flags - difficulty.num_to_find - len(distractors))

    grid_flags = flags_to_find + distractors
    random.shuffle(grid_flags)
    return grid_flags, set(flags_to_find)


# number of selected flags that were really shown in the turn
def count_correct(selected_flags, flags_to_find):
    return len(set(selected_flags) & set(flags_to_find))
