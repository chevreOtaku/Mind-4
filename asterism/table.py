"""The table: one game at a time, two seats, and whoever sits there. The rules judge every move, whoever plays it."""

import secrets
import threading
import time
from datetime import datetime
from typing import Callable, Dict, List, Optional

from asterism import agents, computer
from asterism.archive import Archive
from asterism.constellation import constellation
from asterism.rules import as_text, is_draw, play, read_cell, winner, winning_lines

LEVELS = ("easy", "normal", "hard")
KINDS = ("human", "guest") + LEVELS + tuple(agents.COMMANDS)
NAME_MAX, SAY_MAX = 32, 200
PAUSE = 0.9


class Refused(Exception):
    def __init__(self, status: int, reason: str):
        super().__init__(reason)
        self.status = status


def _clean(text: object, limit: int) -> str:
    return " ".join(str(text or "").split())[:limit]


class Table:
    """`first` is the seat that began; seat = (first + move number) % 2. Side 0 is the Sun, side 1 the Moon: a player
    keeps their side when the beginner changes."""

    def __init__(self, archive: Archive, ask_for: Callable = agents.run_command, pause: float = PAUSE):
        self.archive, self.ask_for, self.pause = archive, ask_for, pause
        self.changed = threading.Condition(threading.RLock())
        self.revision, self.game = 0, 0
        self.seats: List[Dict] = []
        self.moves, self.first, self.talk = (), 0, []
        self.name, self.error = "", ""

    # ---- reading

    def turn(self) -> Optional[int]:
        """The seat to play, or None."""
        over = not self.seats or winner(self.moves) is not None or is_draw(self.moves)
        return None if over else (self.first + len(self.moves)) % 2

    def won_by(self) -> Optional[int]:
        side = winner(self.moves)
        return None if side is None else (self.first + side) % 2

    def snapshot(self) -> Dict:
        with self.changed:
            seats = [{k: s[k] for k in ("kind", "name", "say", "ready")} for s in self.seats]
            return {"revision": self.revision, "game": self.game, "seats": seats, "first": self.first,
                    "moves": list(self.moves), "turn": self.turn(), "winner": self.won_by(),
                    "draw": is_draw(self.moves), "lines": winning_lines(self.moves),
                    "figure": constellation(self.moves), "name": self.name, "error": self.error}

    def wait(self, since: int, seconds: float) -> Dict:
        with self.changed:
            self.changed.wait_for(lambda: self.revision != since, timeout=seconds)
            return self.snapshot()

    def view(self, token: str) -> Dict:
        """What a guest reads at its turn."""
        with self.changed:
            seat = self._seat_of(token)
            sign = "XO"[(seat - self.first) % 2]
            other = self.seats[1 - seat]
            return {**self.snapshot(), "you": seat, "text": f"You are {sign}. Opponent: {other['name']}"
                    + (f' -- says: "{other["say"]}"' if other["say"] else "") + "\n\n" + as_text(self.moves)}

    # ---- writing

    def new(self, seats: List[Dict]) -> None:
        if not isinstance(seats, list) or len(seats) != 2 or any(s.get("kind") not in KINDS for s in seats):
            raise Refused(400, f"two seats are needed, each one of {', '.join(KINDS)}")
        with self.changed:
            self.seats = [{"kind": s["kind"], "name": _clean(s.get("name"), NAME_MAX) or s["kind"], "say": "",
                           "ready": s["kind"] != "guest", "token": secrets.token_hex(16)} for s in seats]
            self._begin(first=0)

    def rematch(self) -> None:
        with self.changed:
            if not self.seats:
                raise Refused(409, "no game yet")
            if self.turn() is not None:
                raise Refused(409, "the game is not over")
            self._begin(first=1 - self.first)

    def _begin(self, first: int) -> None:
        self.game, self.first, self.moves, self.talk = self.game + 1, first, (), []
        self.name = self.error = ""
        for seat in self.seats:
            seat["say"] = ""
        self._bump()

    def join(self, name: object) -> str:
        """A guest AI takes the first free guest seat, and gets its token."""
        with self.changed:
            free = next((s for s in self.seats if not s["ready"]), None)
            if free is None:
                raise Refused(409, "no free guest seat: start a game with a guest first")
            free["ready"], free["name"] = True, _clean(name, NAME_MAX) or free["name"]
            self._bump()
            return free["token"]

    def _seat_of(self, token: str) -> int:
        for index, seat in enumerate(self.seats):
            if token and seat["kind"] == "guest" and secrets.compare_digest(seat["token"].encode(), token.encode()):
                return index
        raise Refused(401, "unknown token")

    def _may_act(self, seat: int, token: str) -> None:
        if self.seats[seat]["kind"] == "guest":
            if self._seat_of(token) != seat:
                raise Refused(409, "not your turn")
        elif token or self.seats[seat]["kind"] != "human":
            raise Refused(409, "not your turn")

    def act(self, cell: object, turn: object, token: str = "", say: object = "") -> None:
        """A human's or a guest's move; `turn` = how many moves they had seen, so a late click plays nothing."""
        with self.changed:
            seat = self.turn()
            if seat is None:
                raise Refused(409, "no game is being played")
            self._may_act(seat, token)
            if turn != len(self.moves):
                raise Refused(409, "the board has changed")
            self._play(seat, read_cell(cell, self.moves), say)

    def _play(self, seat: int, column: int, say: object) -> None:
        self.moves = play(self.moves, column)
        self.error, text = "", _clean(say, SAY_MAX)
        self.seats[seat]["say"] = text
        if text:
            self.talk.append(f"{self.seats[seat]['name']}: {text}")
        if self.turn() is None:
            self._keep()
        self._bump()

    def _keep(self) -> None:
        order = [self.seats[self.first], self.seats[1 - self.first]]
        self.archive.add({"date": datetime.now().isoformat(timespec="seconds"), "moves": list(self.moves),
                          "players": [s["name"] for s in self.seats], "kinds": [s["kind"] for s in self.seats],
                          "began": self.seats.index(order[0]), "winner": self.won_by(), "name": "", "talk": self.talk})

    def christen(self, name: object, token: str = "") -> None:
        """The winner names the constellation, once."""
        with self.changed:
            seat = self.won_by()
            if seat is None or self.name:
                raise Refused(409, "nothing to name")
            self._may_act(seat, token)
            self._christen(name)

    def _christen(self, name: object) -> None:
        text = _clean(name, NAME_MAX)
        if not text:
            raise Refused(400, "an empty name")
        self.name = text
        self.archive.name_last(text)
        self._bump()

    def retry(self) -> None:
        with self.changed:
            if not self.error:
                raise Refused(409, "nothing to retry")
            self.error = ""
            self._bump()

    # ---- the players that play by themselves

    def _bump(self) -> None:
        self.revision += 1
        self.changed.notify_all()
        seat = self.turn()
        naming = seat is None and self.won_by() is not None and not self.name
        actor = self.won_by() if naming else seat
        if actor is None or self.error:
            return
        kind = self.seats[actor]["kind"]
        if kind in agents.COMMANDS or (kind in LEVELS and not naming):
            if all(s["ready"] for s in self.seats):
                key = (self.game, len(self.moves), naming)
                threading.Thread(target=self._think, args=(actor, kind, key), daemon=True).start()

    def _think(self, seat: int, kind: str, key) -> None:
        game, count, naming = key
        started, moves, talk, say, answer, error = time.monotonic(), self.moves[:count], list(self.talk), "", None, ""
        try:
            if naming:
                answer = agents.ask_name(self.ask_for(kind), moves)
            elif kind in LEVELS:
                answer = computer.choose(moves, kind)
            else:
                answer, say = agents.ask_move(self.ask_for(kind), moves, talk)
        except (agents.AgentFailed, OSError) as failure:
            error = f"{self.seats[seat]['name']}: {failure}"
        time.sleep(max(0.0, self.pause - (time.monotonic() - started)))
        with self.changed:
            if (self.game, len(self.moves)) != (game, count) or (naming and self.name):
                return
            if error or (naming and not answer.strip()):
                self.error = error or f"{self.seats[seat]['name']}: no name given"
                self._bump()
            elif naming:
                self._christen(answer)
            else:
                self._play(seat, answer, say)
