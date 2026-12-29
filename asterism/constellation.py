"""A won game becomes a constellation: the winner's stars, the winning line first, then each other star tied to its
nearest neighbour already in the figure. Two games rarely draw the same one."""

from typing import Dict, List

from asterism.rules import Moves, cells, winner, winning_lines


def _distance(a, b) -> int:
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2


def constellation(moves: Moves) -> Dict[str, List]:
    """{"stars": [[column, row]...], "edges": [[i, j]...], "bright": number of edges of the winning line(s)}"""
    lines = winning_lines(moves)
    if not lines:
        return {"stars": [], "edges": [], "bright": 0}
    stars = sorted({cell for line in lines for cell in line})
    edges = [[stars.index(a), stars.index(b)] for line in lines for a, b in zip(line, line[1:])]
    bright = len(edges)
    others = [cell for cell, player in cells(moves).items() if player == winner(moves) and cell not in stars]
    while others:
        near, new = min(((i, c) for i in range(len(stars)) for c in others),
                        key=lambda pair: (_distance(stars[pair[0]], pair[1]), pair))
        others.remove(new)
        stars.append(new)
        edges.append([near, len(stars) - 1])
    return {"stars": [list(s) for s in stars], "edges": edges, "bright": bright}
