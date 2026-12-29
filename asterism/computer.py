"""The computer: a negamax on bitboards, three strengths. Nothing it computes is ever shown to another player."""

import random
import time
from typing import Dict, Optional, Tuple

from asterism.rules import COLUMNS, ROWS, Moves, cells, legal_columns

HEIGHT = ROWS + 1
BOTTOM = sum(1 << (c * HEIGHT) for c in range(COLUMNS))
FULL = BOTTOM * ((1 << ROWS) - 1)
COLUMN = [((1 << ROWS) - 1) << (c * HEIGHT) for c in range(COLUMNS)]
ODD_ROWS = BOTTOM * 0b010101
EVEN_ROWS = BOTTOM * 0b101010
ORDER = (3, 2, 4, 1, 5, 0, 6)
WIN = 1000
DEPTH = {"easy": 2, "normal": 5, "hard": 42}
SECONDS = {"easy": 5.0, "normal": 5.0, "hard": 1.5}
EASY_SLIP = 0.25


class OutOfTime(Exception):
    pass


def bitboards(moves: Moves) -> Tuple[int, int]:
    """(stones of the player to move, all stones)."""
    mine = everything = 0
    to_move = len(moves) % 2
    for (column, row), player in cells(moves).items():
        bit = 1 << (column * HEIGHT + row)
        everything |= bit
        mine |= bit if player == to_move else 0
    return mine, everything


def winning_cells(stones: int, everything: int) -> int:
    """The empty cells that would complete four for `stones`."""
    found = (stones << 1) & (stones << 2) & (stones << 3)
    for shift in (HEIGHT, HEIGHT - 1, HEIGHT + 1):
        pair = (stones << shift) & (stones << 2 * shift)
        found |= pair & (stones << 3 * shift) | pair & (stones >> shift)
        pair = (stones >> shift) & (stones >> 2 * shift)
        found |= pair & (stones << shift) | pair & (stones >> 3 * shift)
    return found & FULL & ~everything


def _count(bits: int) -> int:
    return bin(bits).count("1")


def _estimate(mine: int, everything: int) -> int:
    """Columns fill up in pairs, so late in the game the first player gets the odd rows and the second the even ones:
    a threat on one's own rows is the one that ends up being played."""
    theirs = mine ^ everything
    ours, others = winning_cells(mine, everything), winning_cells(theirs, everything)
    my_rows = EVEN_ROWS if _count(everything) % 2 else ODD_ROWS
    threats = _count(ours) - _count(others) + 2 * (_count(ours & my_rows) - _count(others & ~my_rows))
    centre = _count(mine & COLUMN[3]) - _count(theirs & COLUMN[3])
    return 8 * threats + 2 * centre


def _search(mine: int, everything: int, depth: int, alpha: int, beta: int, table: Dict, deadline: float) -> int:
    """The score for the player to move: WIN + (stones left) when won, so a quicker win is worth more."""
    playable = (everything + BOTTOM) & FULL
    if not playable:
        return 0
    left = COLUMNS * ROWS - _count(everything)
    if winning_cells(mine, everything) & playable:
        return WIN + left
    danger = winning_cells(mine ^ everything, everything)
    forced = danger & playable
    if forced:
        if forced & (forced - 1):
            return -(WIN + left - 1)
        playable = forced
    playable &= ~(danger >> 1)
    if not playable:
        return -(WIN + left - 1)
    if depth <= 0:
        return _estimate(mine, everything)
    if time.monotonic() > deadline:
        raise OutOfTime
    key = (mine, everything, depth)
    if key in table:
        low, high = table[key]
        if low >= beta or low == high:
            return low
        if high <= alpha:
            return high
    best, floor = -10 * WIN, alpha
    for column in ORDER:
        move = playable & COLUMN[column]
        if not move:
            continue
        score = -_search(mine ^ everything, everything | move, depth - 1, -beta, -max(alpha, best), table, deadline)
        best = max(best, score)
        if best >= beta:
            break
    table[key] = (best if best > floor else -10 * WIN, best if best < beta else 10 * WIN)
    return best


def _best(moves: Moves, depth: int, deadline: float, rng: random.Random) -> Tuple[int, int]:
    mine, everything = bitboards(moves)
    playable, table, scores, top = (everything + BOTTOM) & FULL, {}, {}, -10 * WIN
    for column in sorted(legal_columns(moves), key=lambda c: abs(c - 3)):
        move = playable & COLUMN[column]
        if winning_cells(mine, everything) & move:
            return column, WIN + COLUMNS * ROWS
        scores[column] = -_search(mine ^ everything, everything | move, depth - 1, -10 * WIN, 1 - top, table, deadline)
        top = max(top, scores[column])
    equals = [c for c in scores if scores[c] == top]
    nearest = min(abs(c - 3) for c in equals)
    return rng.choice([c for c in equals if abs(c - 3) == nearest]), top


def choose(moves: Moves, level: str, rng: Optional[random.Random] = None) -> int:
    rng = rng or random.Random()
    if level == "easy" and rng.random() < EASY_SLIP:
        return rng.choice(legal_columns(moves))
    limit = min(DEPTH[level], COLUMNS * ROWS - len(moves))
    deadline = time.monotonic() + SECONDS[level]
    column = min(legal_columns(moves), key=lambda c: abs(c - 3))
    for depth in range(1, limit + 1):
        try:
            column, score = _best(moves, depth, deadline, rng)
        except OutOfTime:
            break
        if abs(score) >= WIN:
            break
    return column
