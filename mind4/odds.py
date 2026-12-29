"""The exact chance that each closed cell hides a hole, from what a player sees and nothing else.

Closed cells touching the same numbers are interchangeable: they are counted as one group. Groups linked by a number
form a component, whose arrangements are all counted; the cells touching no number share the holes left."""

import random
from math import comb
from typing import Dict, List, Tuple

from mind4.mines import AROUND, GRID, HOLE, HOLES
from mind4.rules import Cell

Ways = Dict[int, int]


def _groups(known: Dict[Cell, int]) -> Tuple[Dict[Cell, int], List[Tuple[frozenset, List[Cell]]]]:
    """(number cell -> holes still to find around it, [(the numbers touched, the cells)])"""
    needs = {cell: value - sum(known.get(n) == HOLE for n in AROUND[cell]) for cell, value in known.items() if value != HOLE}
    groups: Dict[frozenset, List[Cell]] = {}
    for cell in GRID:
        if cell not in known:
            groups.setdefault(frozenset(n for n in AROUND[cell] if n in needs), []).append(cell)
    return needs, list(groups.items())


def _components(groups):
    """Splits the groups that touch a number into independent sets; neighbours follow each other in each."""
    left, components = [g for g in groups if g[0]], []
    while left:
        component = [left.pop()]
        for numbers, _ in component:                      # grows while it is read
            linked = [g for g in left if g[0] & numbers]
            left = [g for g in left if not g[0] & numbers]
            component.extend(linked)
        components.append(component)
    return components


def _count(component, needs: Dict[Cell, int], most: int):
    """Total holes -> ways, and the same for each group, weighted by the holes it holds."""
    ways: Ways = {}
    held: List[Ways] = [{} for _ in component]
    needs = dict(needs)
    room = {n: sum(len(cells) for numbers, cells in component if n in numbers) for numbers, _ in component for n in numbers}

    def walk(index: int, used: int, count: int, chosen: List[int]) -> None:
        if index == len(component):
            ways[used] = ways.get(used, 0) + count
            for group, holes in zip(held, chosen):
                group[used] = group.get(used, 0) + count * holes
            return
        numbers, cells = component[index]
        for n in numbers:
            room[n] -= len(cells)
        for holes in range(min([len(cells), most - used] + [needs[n] for n in numbers]) + 1):
            if all(needs[n] - holes <= room[n] for n in numbers):
                for n in numbers:
                    needs[n] -= holes
                walk(index + 1, used + holes, count * comb(len(cells), holes), chosen + [holes])
                for n in numbers:
                    needs[n] += holes
        for n in numbers:
            room[n] += len(cells)

    walk(0, 0, 1, [])
    return ways, held


def _times(one: Ways, other: Ways) -> Ways:
    product: Ways = {}
    for a, x in one.items():
        for b, y in other.items():
            product[a + b] = product.get(a + b, 0) + x * y
    return product


def odds(known: Dict[Cell, int]) -> Dict[Cell, float]:
    needs, groups = _groups(known)
    left = HOLES - sum(value == HOLE for value in known.values())
    far = next((cells for numbers, cells in groups if not numbers), [])
    components = _components(groups)
    counts = [_count(component, needs, left) for component in components]

    def total(ways: Ways, weight=lambda far_holes: 1) -> int:
        return sum(count * comb(len(far), left - used) * weight(left - used) for used, count in ways.items() if used <= left)

    everything: Ways = {0: 1}
    for ways, _ in counts:
        everything = _times(everything, ways)
    worlds, chance = total(everything), {}
    for index, component in enumerate(components):
        others: Ways = {0: 1}
        for other, (ways, _) in enumerate(counts):
            if other != index:
                others = _times(others, ways)
        for (_, cells), group in zip(component, counts[index][1]):
            share = total(_times(others, group)) / (worlds * len(cells))
            chance.update({cell: share for cell in cells})
    if far:
        share = total(everything, lambda far_holes: far_holes) / (worlds * len(far))
        chance.update({cell: share for cell in far})
    return chance


def safest(known: Dict[Cell, int], rng: random.Random) -> Cell:
    chance = odds(known)
    least = min(chance.values())
    return rng.choice([cell for cell, risk in chance.items() if risk <= least + 1e-12])
