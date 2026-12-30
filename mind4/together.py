"""A game where one or two players choose AT THE SAME TIME, in secret, on one board they share.

Nobody learns what the other chose, nor what they say, before both choices are played. A game says what a choice is
(`_read`), what the chat's is (`_chat_choice`), and what playing does (`_play`)."""

import threading
import time
from typing import Callable, Dict, List, Optional

from mind4 import agents
from mind4.room import NAME_MAX, SAY_MAX, Refused, Room, clean
from mind4.rules import IllegalMove

PAUSE = 5.0                          # the page takes about that long to show a turn


class Together(Room):
    programs: tuple = ()

    def __init__(self, ask_for: Callable, pause: float, new_crowd: Callable):
        super().__init__(("human", "guest", "chat") + self.programs + tuple(agents.COMMANDS), ask_for, pause, new_crowd)
        self.chosen = None             # the secret somebody chose for this game, or None: it is drawn
        self._clear()

    # ---- what each game says

    def over(self) -> Optional[str]:
        raise NotImplementedError

    def _start(self) -> None:
        """A new game: nothing played yet."""
        raise NotImplementedError

    def _alive(self, seat: int) -> bool:
        return True

    def _read(self, text: object):
        """What a player wrote -> a choice, or IllegalMove with the reason."""
        raise NotImplementedError

    def _read_secret(self, text: object):
        raise Refused(400, "this game hides no word")

    def _read_chat(self, text: object):
        """What a viewer wrote: the same, unless the game wants less of a chat."""
        return self._read(text)

    def _chat_choice(self):
        """What the chat chose this turn; only asked when it spoke."""
        raise NotImplementedError

    def _play(self, choices: List) -> List[str]:
        """Plays the turn, one choice per seat (None = nothing); returns what each seat did, in words."""
        raise NotImplementedError

    def _keep(self) -> None:
        raise NotImplementedError

    def _text_for(self, seat: int) -> str:
        raise NotImplementedError

    def _thinker(self, kind: str, seat: int) -> Callable:
        """A function that takes its time, outside the lock -> (choice, what it says)."""
        raise NotImplementedError

    # ---- reading

    def _seats_seen(self) -> List[Dict]:
        return [{"kind": s["kind"], "name": s["name"], "say": s["say"], "ready": s["ready"], "chose": i in self.choices}
                for i, s in enumerate(self.seats)]

    def view(self, token: str) -> Dict:
        """What a guest reads. Never what the chat is choosing, nor what the other has chosen."""
        with self.changed:
            seat = self._seat_of(token)
            return {"revision": self.revision, "you": seat, "turn": len(self.turns), "over": self.over(), "error": self.error,
                    "to_play": self._to_play(seat), "text": self._text_for(seat)}

    def _to_play(self, seat: int) -> bool:
        return self._full() and self.over() is None and self._alive(seat) and seat not in self.choices

    # ---- writing

    def new(self, seats: List[Dict], secret: object = None) -> None:
        """`secret`: the word to look for, in the games that hide one. A bad one leaves the running game as it is."""
        with self.changed:
            chosen = self._read_secret(secret) if secret else None
            self._sit(seats, (1, 2))
            self.chosen = chosen
            self._begin()

    def rematch(self) -> None:
        with self.changed:
            if self.over() is None:
                raise Refused(409, "the game is not over")
            self.chosen = None
            self._begin()

    def _begin(self) -> None:
        self.game, self.error = self.game + 1, ""
        for seat in self.seats:
            seat["say"] = ""
        self._clear()
        self._bump()

    def _clear(self) -> None:
        self.turns: List[List] = []                    # one choice per seat; None = nothing
        self.told: List[str] = []
        self._start()
        self._new_turn()

    def _new_turn(self) -> None:
        self.choices: Dict[int, tuple] = {}            # seat -> (choice, what it says)
        self.asked = set()
        self.vote_over = False
        if self.crowd:
            self.crowd.release(time.monotonic())

    def act(self, choice: object, turn: object, token: str = "", say: object = "") -> None:
        """A human's or a guest's choice; `turn` = how many turns they had seen."""
        with self.changed:
            seat = self._seat_of(token) if token else next(
                (i for i, s in enumerate(self.seats) if s["kind"] == "human" and self._to_play(i)), None)
            if seat is None or not self._to_play(seat):
                raise Refused(409, "nothing to choose now")
            if turn != len(self.turns):
                raise Refused(409, "the board has changed")
            self._choose(seat, self._read(choice), say)

    def _choose(self, seat: int, choice, say: object) -> None:
        self.choices[seat] = (choice, clean(say, SAY_MAX))
        self._settle()
        self._bump()

    def chat(self, user: object, text: object, host: bool = False) -> str:
        """One message of the chat -> what became of it. The host has no command here and plays like anybody."""
        name = clean(user, NAME_MAX)
        if not name:
            raise Refused(400, "a message needs its `user`")
        with self.changed:
            if self.crowd is None:
                raise Refused(409, "the chat has no seat in this game")
            if not self._full() or self.over() or not self._chat_plays():
                return "ignored"
            try:
                choice = self._read_chat(text)
            except IllegalMove as reason:
                return f"refused: {reason}"
            result = self._heard(name, choice)
            self._settle()
            self._show()
            return result

    def _heard(self, name: str, choice) -> str:
        self.crowd.says(name, choice, time.monotonic())
        return f"vote for {self.crowd.label(choice)}"

    # ---- a turn

    def _chat_plays(self) -> bool:
        return any(s["kind"] == "chat" and self._alive(i) for i, s in enumerate(self.seats))

    def _settle(self) -> None:
        """Plays when every player has chosen and the chat's time is over. The first choice, or the first voice, starts
        the chat's clock; a slow player keeps it open."""
        waited = [i for i, s in enumerate(self.seats) if s["kind"] != "chat" and self._to_play(i)]
        if self._chat_plays() and not self.vote_over:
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
            self.choices[[s["kind"] for s in self.seats].index("chat")] = (self._chat_choice(), "")
        choices = [self.choices.get(i, (None, ""))[0] for i in range(len(self.seats))]
        self.turns.append(choices)
        facts = self._play(choices)
        self.told.append(f"Turn {len(self.turns)}: " + ", ".join(f"{s['name']} {fact}" for s, fact in zip(self.seats, facts)))
        for index, seat in enumerate(self.seats):
            seat["say"] = self.choices.get(index, (None, ""))[1]
            if seat["say"]:
                self.told.append(f"  {seat['name']}: {seat['say']}")
        if self.over():
            self._keep()
        self._new_turn()

    # ---- the players that play by themselves

    def _bump(self) -> None:
        self._show()
        if self.error:
            return
        for index, seat in enumerate(self.seats):
            if seat["kind"] in self.programs + tuple(agents.COMMANDS) and self._to_play(index) and index not in self.asked:
                self.asked.add(index)
                threading.Thread(target=self._think, args=(index, (self.game, len(self.turns)), self._thinker(seat["kind"], index)),
                                 daemon=True).start()

    def _think(self, index: int, key: tuple, thinker: Callable) -> None:
        started, choice, say, error = time.monotonic(), None, "", ""
        try:
            choice, say = thinker()
        except (agents.AgentFailed, OSError, IllegalMove) as failure:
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
                self._choose(index, choice, say)
