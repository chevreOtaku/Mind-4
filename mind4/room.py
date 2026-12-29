"""What every game of the house shares: seats, a guest's token, and a state people wait on."""

import secrets
import threading
import time
from typing import Callable, Dict, List

NAME_MAX, SAY_MAX = 32, 200


class Refused(Exception):
    def __init__(self, status: int, reason: str):
        super().__init__(reason)
        self.status = status


def clean(text: object, limit: int) -> str:
    return " ".join(str(text or "").split())[:limit]


class Room:
    """`_show` = something to see changed. `_bump` = the same, and whoever plays alone may have to play."""

    def __init__(self, kinds, ask_for: Callable, pause: float, new_crowd: Callable):
        self.kinds, self.ask_for, self.pause, self.new_crowd = kinds, ask_for, pause, new_crowd
        self.crowd = None
        self.changed = threading.Condition(threading.RLock())
        self.revision, self.game, self.error = 0, 0, ""
        self.seats: List[Dict] = []

    def snapshot(self) -> Dict:
        raise NotImplementedError

    def _bump(self) -> None:
        raise NotImplementedError

    def _show(self) -> None:
        self.revision += 1
        self.changed.notify_all()

    def wait(self, since: int, seconds: float) -> Dict:
        with self.changed:
            self.changed.wait_for(lambda: self.revision != since, timeout=seconds)
            return self.snapshot()

    def _sit(self, seats: object, counts: tuple) -> None:
        """Checks the seats asked for, then replaces those of the last game."""
        if (not isinstance(seats, list) or len(seats) not in counts
                or any(not isinstance(s, dict) or s.get("kind") not in self.kinds for s in seats)):
            raise Refused(400, f"{' or '.join(map(str, counts))} seats, each one of {', '.join(self.kinds)}")
        chats = [s for s in seats if s["kind"] == "chat"]
        if len(chats) > 1:
            raise Refused(400, "the chat holds one seat, not two")
        self.crowd = self.new_crowd() if chats else None
        self.seats = [{"kind": s["kind"], "name": clean(s.get("name"), NAME_MAX) or s["kind"], "say": "",
                       "ready": s["kind"] != "guest", "token": secrets.token_hex(16)} for s in seats]

    def _full(self) -> bool:
        return all(s["ready"] for s in self.seats)

    def join(self, name: object) -> str:
        """A guest AI takes the first free guest seat, and gets its token."""
        with self.changed:
            free = next((s for s in self.seats if not s["ready"]), None)
            if free is None:
                raise Refused(409, "no free guest seat: start a game with a guest first")
            free["ready"], free["name"] = True, clean(name, NAME_MAX) or free["name"]
            self._bump()
            return free["token"]

    def _seat_of(self, token: str) -> int:
        for index, seat in enumerate(self.seats):
            if token and seat["kind"] == "guest" and secrets.compare_digest(seat["token"].encode(), token.encode()):
                return index
        raise Refused(401, "unknown token")

    def retry(self) -> None:
        with self.changed:
            if not self.error:
                raise Refused(409, "nothing to retry")
            self.error = ""
            self._bump()

    def _breathe(self, started: float) -> None:
        """An instant answer still takes the time to be seen."""
        time.sleep(max(0.0, self.pause - (time.monotonic() - started)))
