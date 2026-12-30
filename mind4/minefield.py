"""The minesweeper's table: one plate for everybody, lives for each."""

import random
import time
from datetime import datetime
from typing import Callable, Dict, FrozenSet, List, Optional

from mind4 import agents, odds
from mind4.archive import Archive
from mind4.crowd import Crowd
from mind4.mines import GRID, HOLE, HOLES, as_text, hide, is_clear, name_of, opened_by, read_cell, seen
from mind4.rules import Cell
from mind4.together import PAUSE, Together

LIVES = {1: 1, 2: 3}                 # players -> lives each
RULES = (f"This is a minesweeper: {HOLES} black holes are hidden behind a 9 x 9 plate, cells A1 (bottom left) to I9 (top right). "
         "Each turn you open one closed cell. A black hole costs you a life, and with none left you are out; "
         "any other cell shows how many of its 8 neighbours hide one. The game is won when every cell without a black hole is open.")
ANSWER = ('Answer with ONE JSON object: {"cell": "<one closed cell, like D3>", "say": "<one short sentence, in French, may be '
          'empty; it is heard once the cell is open>"}')


class Minefield(Together):
    programs = ("random", "careful")

    def __init__(self, archive: Archive, ask_for: Callable = agents.run_command, pause: float = PAUSE,
                 new_crowd: Callable[[], Crowd] = lambda: Crowd(label=name_of), rng: Optional[random.Random] = None):
        self.archive, self.rng = archive, rng or random.Random()
        super().__init__(ask_for, pause, new_crowd)

    def _start(self) -> None:
        self.holes: FrozenSet[Cell] = frozenset()
        self.opened: FrozenSet[Cell] = frozenset()
        self.lives = [LIVES[len(self.seats)]] * len(self.seats) if self.seats else []

    def over(self) -> Optional[str]:
        if not self.seats or not self.turns:
            return None
        return "lost" if not any(self.lives) else "won" if is_clear(self.opened, self.holes) else None

    def _alive(self, seat: int) -> bool:
        return self.lives[seat] > 0

    def snapshot(self) -> Dict:
        with self.changed:
            over, last = self.over(), self.turns[-1] if self.turns else []
            return {"revision": self.revision, "game": self.game, "turn": len(self.turns), "over": over, "error": self.error,
                    "seats": [{**seat, "lives": lives} for seat, lives in zip(self._seats_seen(), self.lives)],
                    "open": {name_of(c): v for c, v in seen(self.opened, self.holes).items()},
                    "last": [cell and name_of(cell) for cell in last],
                    "holes": sorted(map(name_of, self.holes)) if over else [], "hidden": HOLES - len(self.opened & self.holes),
                    "lives_max": LIVES.get(len(self.seats), 0),
                    "chat": self.crowd.seen(time.monotonic()) if self.crowd else None}

    def _text_for(self, seat: int) -> str:
        lines = [f"You are {self.seats[seat]['name']}. Turn {len(self.turns) + 1}. Your lives: {self.lives[seat]}."]
        if len(self.seats) > 1:
            other = f"{self.seats[1 - seat]['name']} (lives: {self.lives[1 - seat]})"
            lines.append(f"{other} plays on the same plate, with you: each of you chooses a cell without knowing the other's, then both open "
                         "together. Either of you can finish it alone if the other is out.")
        return "\n".join(lines + ["", as_text(seen(self.opened, self.holes))] + (["", "So far:"] + self.told if self.told else []))

    def _read(self, text: object) -> Cell:
        return read_cell(text, self.opened)

    def _chat_choice(self) -> Cell:
        return self.crowd.time_up()

    def _play(self, cells: List[Optional[Cell]]) -> List[str]:
        chosen = [cell for cell in cells if cell]
        self.holes = self.holes or hide(chosen, self.rng)
        self.opened = self.opened.union(*(opened_by(cell, self.holes) for cell in chosen))
        self.lives = [lives - (cell in self.holes) for lives, cell in zip(self.lives, cells)]
        known = seen(self.opened, self.holes)
        return ["opened nothing" if not cell else f"opened {name_of(cell)} ({known[cell]})" if known[cell] != HOLE
                else f"opened {name_of(cell)} (BLACK HOLE)" + ("" if lives else " and is OUT") for cell, lives in zip(cells, self.lives)]

    def _keep(self) -> None:
        self.archive.add({"date": datetime.now().isoformat(timespec="seconds"), "players": [s["name"] for s in self.seats],
                          "kinds": [s["kind"] for s in self.seats], "result": self.over(), "lives": self.lives,
                          "holes": sorted(map(name_of, self.holes)), "turns": [[c and name_of(c) for c in t] for t in self.turns],
                          "told": self.told})

    def _thinker(self, kind: str, seat: int) -> Callable:
        known, text = seen(self.opened, self.holes), self._text_for(seat)
        if kind == "random":
            return lambda: (random.choice([c for c in GRID if c not in known]), "")
        if kind == "careful":
            return lambda: (odds.safest(known, random.Random()), "")
        return lambda: agents.ask_cell(self.ask_for(kind), f"{RULES}\n\n{text}\n\n{ANSWER}", lambda c: read_cell(c, known), ANSWER)
