"""The minesweeper's rules, pure: black holes hidden behind a 9 x 9 plate, cells A1 (bottom left) to I9.

`seen` is all a player ever knows: open cell -> how many of its neighbours hide a hole, or HOLE for one already hit."""

import random
import re
from typing import Dict, FrozenSet, Iterable, List

from mind4.rules import Cell, IllegalMove

SIZE, HOLES = 9, 10
LETTERS = "ABCDEFGHI"
HOLE = -1
GRID = tuple((c, r) for r in range(SIZE) for c in range(SIZE))


def around(cell: Cell) -> List[Cell]:
    column, row = cell
    return [(c, r) for c in range(max(0, column - 1), min(SIZE, column + 2))
            for r in range(max(0, row - 1), min(SIZE, row + 2)) if (c, r) != cell]


AROUND = {cell: around(cell) for cell in GRID}


def hide(first: Iterable[Cell], rng: random.Random) -> FrozenSet[Cell]:
    """The holes are placed after the first turn: never on its cells nor beside them, so it always opens an area."""
    spared = {near for cell in first for near in [cell, *AROUND[cell]]}
    return frozenset(rng.sample([cell for cell in GRID if cell not in spared], HOLES))


def opened_by(cell: Cell, holes: FrozenSet[Cell]) -> FrozenSet[Cell]:
    """The cells one choice opens: itself, and the whole area around when nothing is near."""
    done, todo = set(), [cell]
    while todo:
        here = todo.pop()
        if here in done:
            continue
        done.add(here)
        if here not in holes and not holes.intersection(AROUND[here]):
            todo.extend(AROUND[here])
    return frozenset(done)


def seen(opened: Iterable[Cell], holes: FrozenSet[Cell]) -> Dict[Cell, int]:
    return {cell: HOLE if cell in holes else len(holes.intersection(AROUND[cell])) for cell in opened}


def is_clear(opened: Iterable[Cell], holes: FrozenSet[Cell]) -> bool:
    return bool(holes) and len(set(opened) | holes) == SIZE * SIZE


def name_of(cell: Cell) -> str:
    return f"{LETTERS[cell[0]]}{cell[1] + 1}"


def read_cell(text: object, opened: Iterable[Cell]) -> Cell:
    found = re.fullmatch(r"\s*([A-Ia-i])\s*([1-9])\s*", text) if isinstance(text, str) else None
    if not found:
        raise IllegalMove(f"{text!r} is not a cell: a letter from A to I and a number from 1 to 9 (D3)")
    cell = (LETTERS.index(found[1].upper()), int(found[2]) - 1)
    if cell in opened:
        raise IllegalMove(f"{name_of(cell)} is already open")
    return cell


def as_text(known: Dict[Cell, int]) -> str:
    """What an AI reads. Facts only: never a risk, a deduction or advice."""
    def sign(cell):
        return "#" if cell not in known else "*" if known[cell] == HOLE else str(known[cell])
    rows = [f"{r + 1}  " + " ".join(sign((c, r)) for c in range(SIZE)) for r in reversed(range(SIZE))]
    closed = " ".join(name_of(cell) for cell in GRID if cell not in known)
    left = HOLES - sum(value == HOLE for value in known.values())
    return "\n".join(rows + ["   " + " ".join(LETTERS), "", "# closed, * black hole already hit, 0-8 black holes touching this cell",
                             f"Black holes still hidden: {left}", f"Closed cells: {closed}"])
