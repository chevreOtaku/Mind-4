"""Hidden Sun: a secret word, and for each word said, how close it is in MEANING, in degrees. One or two seats look for
the same word at the same time; nobody has lives, there are only so many turns."""

import random
import time
from datetime import datetime
from typing import Callable, Dict, List, Optional

from mind4 import agents
from mind4.archive import Archive
from mind4.crowd import Crowd
from mind4.lexicon import FOUND, Lexicon, french
from mind4.rules import IllegalMove
from mind4.together import PAUSE, Together

TURNS, HINT_AT, HINT_EVERY = 40, 10, 5
RANKED = 1000                        # a word's place is told when it is among that many closest
RECENT = 150                         # secrets that do not come back yet
RULES = (f"You are looking for a secret French word. Each turn you say one French word, a noun, a verb or an adjective, and you learn its "
         "temperature: how close its MEANING is to the secret, never its spelling. 100 degrees is the secret itself, 0 is far, below 0 has "
         f"nothing to do with it. Among the {RANKED} closest words you also learn its place, #1 being the closest. Words that go together (sea, boat) are close "
         f"too, not only synonyms. The game stops after {TURNS} turns.")
ANSWER = ('Answer with ONE JSON object: {"word": "<one French word nobody has said yet>", "say": "<one short sentence, in French, may be '
          'empty; it is heard once your word is shown>"}')
TRIES = 6


def hint_of(word: str, turns: int) -> str:
    """'P _ _ _' once people are stuck: nothing, then one letter more every few turns, never the whole word."""
    if turns < HINT_AT:
        return ""
    shown = min(1 + (turns - HINT_AT) // HINT_EVERY, len(word) - 1)
    return " ".join(letter.upper() if i < shown else "_" for i, letter in enumerate(word))


def fits(word: str, hint: str) -> bool:
    letters = hint.split()
    return not letters or (len(word) == len(letters) and all(h in ("_", c.upper()) for h, c in zip(letters, word)))


def explore(lexicon: Lexicon, degrees: Dict[int, int], hint: str, rng: random.Random) -> str:
    """A program's next word, from what everybody sees: a common word at first, then a neighbour of one of the hottest."""
    common = range(6000)
    if hint:
        common = [w for w in common if fits(lexicon.words[w], hint)] or common
    allowed = set(common) - set(degrees)
    warm = [w for w in sorted(degrees, key=degrees.get, reverse=True)[:3] if degrees[w] > 0]
    if not allowed or not warm:
        return lexicon.words[rng.choice(sorted(allowed) or [w for w in range(len(lexicon.words)) if w not in degrees])]
    start = rng.choices(warm, weights=[degrees[w] for w in warm])[0]
    near = [w for w in lexicon.nearest(start) if w in allowed][:4]
    return lexicon.words[rng.choice(near)]


class HiddenSun(Together):
    programs = ("explorer",)

    def __init__(self, archive: Archive, ask_for: Callable = agents.run_command, pause: float = PAUSE,
                 new_crowd: Callable[[], Crowd] = Crowd, rng: Optional[random.Random] = None, lexicon: Optional[Lexicon] = None):
        self.archive, self.rng, self.lexicon = archive, rng or random.Random(), lexicon or french()
        super().__init__(ask_for, pause, new_crowd)

    def _start(self) -> None:
        self.guesses: List[Dict] = []            # in the order they were shown
        self.said: Dict[int, int] = {}           # word -> its degrees
        self.voices: Dict[str, str] = {}         # viewer -> their name as they write it
        if self.seats:
            recent = {game["secret"] for game in self.archive.games[-RECENT:]}
            drawn = self.rng.choice([w for w in self.lexicon.secrets if self.lexicon.words[w] not in recent] or self.lexicon.secrets)
            self._hide(*(self.chosen or (drawn, self.lexicon.words[drawn])))

    def _read_secret(self, text: object):
        return self.lexicon.read(text)

    def _hide(self, secret: int, form: str) -> None:
        """`form`: the secret as it is written at the end; any other form of the word finds it."""
        self.form = form
        self.secret, self.ranks = secret, self.lexicon.ranks(secret)
        self.degrees = [self.lexicon.degrees(rank) for rank in self.ranks]

    def over(self) -> Optional[str]:
        if not self.seats or not self.turns:
            return None
        return "won" if self.secret in self.said else "lost" if len(self.turns) >= TURNS else None

    def _hint(self) -> str:
        return hint_of(self.form, len(self.turns)) if self.seats else ""

    def snapshot(self) -> Dict:
        with self.changed:
            over = self.over()
            chat = None
            if self.crowd:                       # how many viewers proposed, never which words
                chat = {"proposals": len(self.crowd.votes), "left": self.crowd.left(time.monotonic())}
            return {"revision": self.revision, "game": self.game, "turn": len(self.turns), "turns_max": TURNS, "over": over,
                    "error": self.error, "seats": self._seats_seen(), "guesses": self.guesses, "hint": self._hint(),
                    "secret": self.form if over else None, "chosen": bool(self.chosen), "chat": chat}

    def _text_for(self, seat: int) -> str:
        lines = [RULES, "", f"You are {self.seats[seat]['name']}. Turn {len(self.turns) + 1} of {TURNS}."]
        if len(self.seats) > 1:
            lines.append(f"{self.seats[1 - seat]['name']} looks for the same word: each of you chooses without knowing the other's, then both are shown.")
        if self.chosen:
            lines.append("Somebody chose this word for you: it was not drawn from a list.")
        if self._hint():
            lines.append(f"The secret starts like this, one sign per letter: {self._hint()}")
        if self.guesses:
            best = sorted(self.guesses, key=lambda guess: -guess["degrees"])
            lines += ["", "Said so far, the hottest first:"] + [f"{g['degrees']:>4}  {g['word']}{' #%d' % g['rank'] if g['rank'] else ''}  ({self.seats[g['seat']]['name']}, turn {g['turn']})"
                                                               for g in best]
            lines += ["", "The last turns:"] + self.told[-8:]
        if self.over():
            lines += ["", f"The secret was: {self.form}"]
        return "\n".join(lines)

    def _read(self, text: object):
        return self._unsaid(text, self.said)

    def _unsaid(self, text: object, said: Dict[int, int]):
        word, form = self.lexicon.read(text)
        if word in said:
            raise IllegalMove(f"{form} has already been said")
        return word, form

    def _heard(self, name: str, choice) -> str:
        self.voices[name.casefold()] = name
        self.crowd.says(name, choice, time.monotonic())
        return f"heard: {choice[1]}"

    def _chat_choice(self):
        """The hottest word proposed; the first to have said it gets their name on it."""
        voice, (word, form) = max(self.crowd.votes.items(), key=lambda item: self.degrees[item[1][0]])
        return word, form, self.voices[voice]

    def _play(self, choices: List) -> List[str]:
        facts = []
        for seat, choice in enumerate(choices):
            if not choice:
                facts.append("said nothing")
                continue
            word, form = choice[:2]
            self.said[word] = self.degrees[word]
            self.guesses.append({"turn": len(self.turns), "seat": seat, "word": form, "degrees": self.degrees[word],
                                 "rank": self.ranks[word] if self.ranks[word] <= RANKED else None,
                                 "by": choice[2] if len(choice) > 2 else ""})
            facts.append(f"said {form} ({self.degrees[word]} degrees)" if self.degrees[word] < FOUND else f"said {form}: THE SECRET")
        return facts

    def _keep(self) -> None:
        self.archive.add({"date": datetime.now().isoformat(timespec="seconds"), "players": [s["name"] for s in self.seats],
                          "kinds": [s["kind"] for s in self.seats], "result": self.over(), "secret": self.form, "chosen": bool(self.chosen),
                          "turns": len(self.turns), "guesses": self.guesses, "told": self.told})

    def _thinker(self, kind: str, seat: int) -> Callable:
        said, hint, text = dict(self.said), self._hint(), self._text_for(seat)
        if kind == "explorer":
            return lambda: (self._unsaid(explore(self.lexicon, said, hint, random.Random()), said), "")
        return lambda: agents.ask_cell(self.ask_for(kind), f"{text}\n\n{ANSWER}", lambda word: self._unsaid(word, said), ANSWER,
                                       key="word", tries=TRIES)
