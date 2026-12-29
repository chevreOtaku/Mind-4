"""The minesweeper's table: one plate for everybody, and one or two players who choose AT THE SAME TIME, in secret.

Nobody learns what the other chose, nor what they say, before both cells open together."""

import random
import threading
import time
from datetime import datetime
from typing import Callable, Dict, FrozenSet, List, Optional

from mind4 import agents, odds
from mind4.archive import Archive
from mind4.crowd import Crowd
from mind4.mines import GRID, HOLE, HOLES, as_text, hide, is_clear, name_of, opened_by, read_cell, seen
from mind4.room import NAME_MAX, SAY_MAX, Refused, Room, clean
from mind4.rules import Cell, IllegalMove

PROGRAMS = ("random", "careful")
KINDS = ("human", "guest", "chat") + PROGRAMS + tuple(agents.COMMANDS)
LIVES = {1: 1, 2: 3}                 # players -> lives each
PAUSE = 5.0                          # the page takes about that long to show a turn
RULES = (f"This is a minesweeper: {HOLES} black holes are hidden behind a 9 x 9 plate, cells A1 (bottom left) to I9 (top right). "
         "Each turn you open one closed cell. A black hole costs you a life, and with none left you are out; any other cell shows how many of its 8 neighbours hide one. "
         "The game is won when every cell without a black hole is open.")
ANSWER = ('Answer with ONE JSON object: {"cell": "<one closed cell, like D3>", "say": "<one short sentence, in French, may be '
          'empty; it is heard once the cell is open>"}')


class Minefield(Room):
    def __init__(self, archive: Archive, ask_for: Callable = agents.run_command, pause: float = PAUSE,
                 new_crowd: Callable[[], Crowd] = lambda: Crowd(label=name_of), rng: Optional[random.Random] = None):
        super().__init__(KINDS, ask_for, pause, new_crowd)
        self.archive, self.rng = archive, rng or random.Random()
        self._clear()

    def _clear(self) -> None:
        self.holes: FrozenSet[Cell] = frozenset()
        self.opened: FrozenSet[Cell] = frozenset()
        self.turns: List[List[Optional[Cell]]] = []    # one cell per seat; None = the chat stayed silent
        self.told: List[str] = []
        self.lives = [LIVES[len(self.seats)]] * len(self.seats) if self.seats else []
        self._new_turn()

    def _new_turn(self) -> None:
        self.choices: Dict[int, tuple] = {}            # seat -> (cell, what it says)
        self.asked = set()
        self.vote_over = False
        if self.crowd:
            self.crowd.release(time.monotonic())

    # ---- reading

    def over(self) -> Optional[str]:
        if not self.seats or not self.turns:
            return None
        return "lost" if not any(self.lives) else "won" if is_clear(self.opened, self.holes) else None

    def snapshot(self) -> Dict:
        with self.changed:
            over, last = self.over(), self.turns[-1] if self.turns else []
            return {"revision": self.revision, "game": self.game, "turn": len(self.turns), "over": over, "error": self.error,
                    "seats": [{"kind": s["kind"], "name": s["name"], "say": s["say"], "ready": s["ready"], "chose": i in self.choices,
                               "lives": self.lives[i]}
                              for i, s in enumerate(self.seats)],
                    "open": {name_of(c): v for c, v in seen(self.opened, self.holes).items()},
                    "last": [cell and name_of(cell) for cell in last],
                    "holes": sorted(map(name_of, self.holes)) if over else [], "hidden": HOLES - len(self.opened & self.holes),
                    "lives_max": LIVES.get(len(self.seats), 0),
                    "chat": self.crowd.seen(time.monotonic()) if self.crowd else None}

    def view(self, token: str) -> Dict:
        """What a guest reads. Never the votes, nor that the other has already chosen a given cell."""
        with self.changed:
            seat = self._seat_of(token)
            return {"revision": self.revision, "you": seat, "turn": len(self.turns), "over": self.over(), "error": self.error,
                    "to_play": self._to_play(seat), "text": self._text_for(seat)}

    def _to_play(self, seat: int) -> bool:
        return self._full() and self.over() is None and self.lives[seat] > 0 and seat not in self.choices

    def _text_for(self, seat: int) -> str:
        lines = [f"You are {self.seats[seat]['name']}. Turn {len(self.turns) + 1}. Your lives: {self.lives[seat]}."]
        if len(self.seats) > 1:
            other = f"{self.seats[1 - seat]['name']} (lives: {self.lives[1 - seat]})"
            lines.append(f"{other} plays on the same plate, with you: each of you chooses a cell without knowing the other's, then both open "
                         "together. Either of you can finish it alone if the other is out.")
        return "\n".join(lines + ["", as_text(seen(self.opened, self.holes))] + (["", "So far:"] + self.told if self.told else []))

    # ---- writing

    def new(self, seats: List[Dict]) -> None:
        with self.changed:
            self._sit(seats, (1, 2))
            self._begin()

    def rematch(self) -> None:
        with self.changed:
            if self.over() is None:
                raise Refused(409, "the game is not over")
            self._begin()

    def _begin(self) -> None:
        self.game, self.error = self.game + 1, ""
        for seat in self.seats:
            seat["say"] = ""
        self._clear()
        self._bump()

    def act(self, cell: object, turn: object, token: str = "", say: object = "") -> None:
        """A human's or a guest's choice; `turn` = how many turns they had seen."""
        with self.changed:
            seat = self._seat_of(token) if token else next(
                (i for i, s in enumerate(self.seats) if s["kind"] == "human" and self._to_play(i)), None)
            if seat is None or not self._to_play(seat):
                raise Refused(409, "nothing to choose now")
            if turn != len(self.turns):
                raise Refused(409, "the plate has changed")
            self._choose(seat, read_cell(cell, self.opened), say)

    def _choose(self, seat: int, cell: Cell, say: object) -> None:
        self.choices[seat] = (cell, clean(say, SAY_MAX))
        self._settle()
        self._bump()

    def chat(self, user: object, text: object, host: bool = False) -> str:
        """One message of the chat -> what became of it. The host has no command here and votes like anybody."""
        name = clean(user, NAME_MAX)
        if not name:
            raise Refused(400, "a message needs its `user`")
        with self.changed:
            if self.crowd is None:
                raise Refused(409, "the chat has no seat in this game")
            if not self._full() or self.over() or not self._voting():
                return "ignored"
            try:
                cell = read_cell(text, self.opened)
            except IllegalMove as reason:
                return f"refused: {reason}"
            self.crowd.says(name, cell, time.monotonic())
            self._settle()
            self._show()
            return f"vote for {name_of(cell)}"

    # ---- a turn

    def _voting(self) -> bool:
        return any(s["kind"] == "chat" and lives > 0 for s, lives in zip(self.seats, self.lives))

    def _settle(self) -> None:
        """Opens the cells when every player has chosen and the vote is over. The first choice, or the first voice,
        starts the chat's clock; a slow player keeps the vote open."""
        waited = [i for i, s in enumerate(self.seats) if s["kind"] != "chat" and self._to_play(i)]
        if self._voting() and not self.vote_over:
            if self.crowd.ends is None and (self.choices or self.crowd.votes):
                self.crowd.ends = time.monotonic() + self.crowd.vote_seconds
            if self.crowd.ends is not None and self.crowd.ends != self.crowd.armed:
                self.crowd.armed = self.crowd.ends
                alarm = threading.Timer(max(0.0, self.crowd.ends - time.monotonic()), self._ring, ((self.game, len(self.turns)),))
                alarm.daemon = True
                alarm.start()
        elif not waited and (self.choices or self.crowd.votes):
            self._open()

    def _ring(self, key: tuple) -> None:
        with self.changed:
            if key == (self.game, len(self.turns)) and self.over() is None:
                self.vote_over = True
                self._settle()
                self._bump()

    def _open(self) -> None:
        if self.crowd and self.crowd.votes:
            self.choices[[s["kind"] for s in self.seats].index("chat")] = (self.crowd.time_up(), "")
        cells = [self.choices.get(i, (None, ""))[0] for i in range(len(self.seats))]
        chosen = [cell for cell in cells if cell]
        self.holes = self.holes or hide(chosen, self.rng)
        self.opened = self.opened.union(*(opened_by(cell, self.holes) for cell in chosen))
        self.lives = [lives - (cell in self.holes) for lives, cell in zip(self.lives, cells)]
        self.turns.append(cells)
        self._tell(cells)
        if self.over():
            self._keep()
        self._new_turn()

    def _tell(self, cells: List[Optional[Cell]]) -> None:
        """The turn in words, for the AIs: who opened what, then what they said."""
        known, facts, said = seen(self.opened, self.holes), [], []
        for index, (seat, cell) in enumerate(zip(self.seats, cells)):
            seat["say"] = self.choices.get(index, (None, ""))[1]
            facts.append(f"{seat['name']} " + (f"opened {name_of(cell)} ({'BLACK HOLE' if known[cell] == HOLE else known[cell]})"
                                               if cell else "opened nothing"))
            if cell in self.holes and not self.lives[index]:
                facts[-1] += " and is OUT"
            if seat["say"]:
                said.append(f"  {seat['name']}: {seat['say']}")
        self.told += [f"Turn {len(self.turns)}: " + ", ".join(facts)] + said

    def _keep(self) -> None:
        self.archive.add({"date": datetime.now().isoformat(timespec="seconds"), "players": [s["name"] for s in self.seats],
                          "kinds": [s["kind"] for s in self.seats], "result": self.over(), "lives": self.lives,
                          "holes": sorted(map(name_of, self.holes)), "turns": [[c and name_of(c) for c in t] for t in self.turns],
                          "told": self.told})

    # ---- the players that play by themselves

    def _bump(self) -> None:
        self._show()
        if self.error:
            return
        for index, seat in enumerate(self.seats):
            if seat["kind"] in PROGRAMS + tuple(agents.COMMANDS) and self._to_play(index) and index not in self.asked:
                self.asked.add(index)
                threading.Thread(target=self._think, args=(index, seat["kind"], (self.game, len(self.turns)), self._text_for(index),
                                                           seen(self.opened, self.holes)), daemon=True).start()

    def _think(self, index: int, kind: str, key: tuple, text: str, known: Dict[Cell, int]) -> None:
        started, cell, say, error = time.monotonic(), None, "", ""
        try:
            if kind == "random":
                cell = random.choice([c for c in GRID if c not in known])
            elif kind == "careful":
                cell = odds.safest(known, random.Random())
            else:
                cell, say = agents.ask_cell(self.ask_for(kind), f"{RULES}\n\n{text}\n\n{ANSWER}", lambda c: read_cell(c, known), ANSWER)
        except (agents.AgentFailed, OSError) as failure:
            error = f"{self.seats[index]['name']}: {failure}"
        self._breathe(started)
        with self.changed:
            if key != (self.game, len(self.turns)):
                return
            if error:
                self.error = error
                self.asked.discard(index)
                self._show()
            else:
                self._choose(index, cell, say)
