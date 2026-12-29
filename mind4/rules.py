"""The rules, pure: a game is the tuple of its columns played (0-6), in order. Player 0 always plays first here.

People and AIs name a cell by its column's letter and its row, from the bottom: A1 to G6."""

import re
from typing import Dict, List, Optional, Tuple

COLUMNS, ROWS, GOAL = 7, 6, 4
LETTERS = "ABCDEFG"
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))
Moves = Tuple[int, ...]
Cell = Tuple[int, int]


class IllegalMove(ValueError):
    pass


def cells(moves: Moves) -> Dict[Cell, int]:
    """(column, row) -> player; row 0 is the bottom."""
    heights, grid = [0] * COLUMNS, {}
    for index, column in enumerate(moves):
        grid[(column, heights[column])] = index % 2
        heights[column] += 1
    return grid


def _run(grid: Dict[Cell, int], start: Cell, step: Cell) -> List[Cell]:
    """The aligned cells of the same player through `start`, in order."""
    player, line = grid[start], [start]
    for sign in (1, -1):
        column, row = start[0] + sign * step[0], start[1] + sign * step[1]
        while grid.get((column, row)) == player:
            line.append((column, row))
            column, row = column + sign * step[0], row + sign * step[1]
    return sorted(line)


def winning_lines(moves: Moves) -> Tuple[Tuple[Cell, ...], ...]:
    """Every line the LAST move completes (one move can complete several)."""
    if not moves:
        return ()
    grid = cells(moves)
    last = (moves[-1], moves.count(moves[-1]) - 1)
    runs = (_run(grid, last, step) for step in DIRECTIONS)
    return tuple(tuple(run) for run in runs if len(run) >= GOAL)


def winner(moves: Moves) -> Optional[int]:
    return (len(moves) - 1) % 2 if winning_lines(moves) else None


def is_draw(moves: Moves) -> bool:
    return len(moves) == COLUMNS * ROWS and not winning_lines(moves)


def legal_columns(moves: Moves) -> Tuple[int, ...]:
    if winning_lines(moves):
        return ()
    return tuple(c for c in range(COLUMNS) if moves.count(c) < ROWS)


def play(moves: Moves, column: int) -> Moves:
    if type(column) is not int or column not in legal_columns(moves):
        raise IllegalMove(f"column {column!r} cannot be played")
    return moves + (column,)


def landing(moves: Moves, column: int) -> str:
    """The name of the cell where a star dropped in this column stops."""
    return f"{LETTERS[column]}{moves.count(column) + 1}"


def read_cell(text: object, moves: Moves) -> int:
    """"D3", "d3" or "D" -> the column. A row that is not where the star would land is refused: whoever wrote it was
    looking at another board (a late message), or forgot that stars fall."""
    found = re.fullmatch(r"\s*([A-Ga-g])\s*([1-6])?\s*", text) if isinstance(text, str) else None
    if not found:
        raise IllegalMove(f"{text!r} is not a cell: a letter from A to G, and its row if you like (D3)")
    column = LETTERS.index(found[1].upper())
    if column not in legal_columns(moves):
        raise IllegalMove(f"column {LETTERS[column]} is full" if moves.count(column) == ROWS else "the game is over")
    if found[2] and int(found[2]) != moves.count(column) + 1:
        raise IllegalMove(f"a star dropped in {LETTERS[column]} lands on {landing(moves, column)}, not {found[0].strip().upper()}")
    return column


def as_text(moves: Moves) -> str:
    """What an AI reads: the grid and where a star would land. Facts only -- never a threat, a score or advice."""
    grid, signs = cells(moves), "XO"
    rows = [f"{r + 1}  " + " ".join(signs[grid[(c, r)]] if (c, r) in grid else "." for c in range(COLUMNS))
            for r in reversed(range(ROWS))]
    playable = " ".join(landing(moves, c) for c in legal_columns(moves)) or "none"
    played = " ".join(landing(moves[:i], c) for i, c in enumerate(moves)) or "none"
    return "\n".join(rows + ["   " + " ".join(LETTERS), "", f"Playable cells: {playable}", f"Moves so far: {played}"])
