"""A chat that holds ONE seat, pure: it is given the time and never reads a clock. What it votes for is a column here, a
cell in another game: `label` gives its name.

Two ways to play: the VOTE (the most wanted column is played), or a CHALLENGER (one viewer's cells count, nobody
else's). Only names and cells come out of here: no free text written by a viewer ever reaches the screen."""

from typing import Callable, Dict, Hashable, List, Optional

from mind4.rules import LETTERS

VOTE_SECONDS, CHALLENGER_SECONDS = 20.0, 45.0
VOLUNTEERS_MAX = 50


class Crowd:
    def __init__(self, vote_seconds: float = VOTE_SECONDS, challenger_seconds: float = CHALLENGER_SECONDS,
                 label: Callable[[Hashable], str] = LETTERS.__getitem__):
        self.label = label
        self.vote_seconds, self.challenger_seconds = vote_seconds, challenger_seconds
        self.volunteers: Dict[int, str] = {}      # ticket -> name; a ticket never changes hands
        self.tickets = 0
        self.challenger: Optional[str] = None
        self.armed: Optional[float] = None        # the deadline an alarm is already set for
        self.new_turn(0.0)

    def new_turn(self, now: float) -> None:
        """The chat has a move to play. A challenger has a time limit; a vote waits for its first voice."""
        self.votes: Dict[str, Hashable] = {}         # viewer -> column, the oldest standing vote first
        self.duel = self.challenger is not None   # False for one move when the challenger let the time run out
        self.ends = now + self.challenger_seconds if self.duel else None

    def volunteer(self, name: str) -> Optional[int]:
        """Their ticket (the same one if they ask twice); None when the list is full or they already play."""
        held = next((t for t, n in self.volunteers.items() if n.casefold() == name.casefold()), None)
        if held or self._is_challenger(name) or len(self.volunteers) >= VOLUNTEERS_MAX:
            return held
        self.tickets += 1
        self.volunteers[self.tickets] = name
        return self.tickets

    def choose(self, who: str, now: float) -> Optional[str]:
        """The host picks a volunteer, by ticket or by name. The running vote is dropped: the duel starts now."""
        wanted = who.strip().lstrip("@").casefold()
        ticket = next((t for t, n in self.volunteers.items() if wanted in (str(t), n.casefold())), None)
        if ticket is None:
            return None
        self.challenger = self.volunteers.pop(ticket)
        self.new_turn(now)
        return self.challenger

    def release(self, now: float) -> None:
        self.challenger = None
        self.new_turn(now)

    def _is_challenger(self, name: str) -> bool:
        return self.challenger is not None and name.casefold() == self.challenger.casefold()

    def says(self, name: str, column: Hashable, now: float) -> Optional[Hashable]:
        """A viewer names a column: the one to play at once (the challenger's), or None."""
        if self.duel:
            return column if self._is_challenger(name) else None
        voter = name.casefold()
        if self.votes.get(voter) != column:
            self.votes.pop(voter, None)           # who changes their mind goes to the back
            self.votes[voter] = column
        if self.ends is None:
            self.ends = now + self.vote_seconds
        return None

    def time_up(self) -> Optional[Hashable]:
        """The clock ran out: the column voted, or None when a silent challenger hands this one move to the chat."""
        if self.duel:
            self.duel, self.ends = False, None
            return None
        count = self.tally()
        return max(count, key=count.get)          # a tie: `max` keeps the first, and the oldest vote comes first

    def tally(self) -> Dict[Hashable, int]:
        count: Dict[Hashable, int] = {}
        for column in self.votes.values():
            count[column] = count.get(column, 0) + 1
        return count

    def left(self, now: float) -> Optional[float]:
        return None if self.ends is None else round(max(0.0, self.ends - now), 2)

    def seen(self, now: float) -> Dict:
        volunteers: List = [{"ticket": t, "name": n} for t, n in self.volunteers.items()]
        return {"challenger": self.challenger, "duel": self.duel, "volunteers": volunteers,
                "votes": {self.label(c): n for c, n in self.tally().items()},
                "left": self.left(now)}
