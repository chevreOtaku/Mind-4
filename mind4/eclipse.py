"""Eclipse, a hangman: each wrong letter pushes the moon over the sun. One or two seats look for the letters of the same
word at the same time, with lives of their own."""

import random
import time
from collections import Counter
from datetime import datetime
from typing import Callable, Dict, List, Optional

from mind4 import agents
from mind4.archive import Archive
from mind4.crowd import Crowd
from mind4.lexicon import Lexicon, french, plain
from mind4.rules import IllegalMove
from mind4.together import PAUSE, Together

ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
USUAL = "EAISNRTOLUDCMPVGFBHQJXYZKW"     # the letters of French, the most used first
SHORTEST = 5
LIVES = {1: 7, 2: 5}                     # players -> lives each
RECENT = 150                             # secrets that do not come back yet
RULES = ("You are playing hangman in French. The secret is one French word, singular or infinitive. Each turn you say one letter: every place "
         "where it stands is shown, or it costs you a life if it is nowhere. Accents do not count: E also shows É, È and Ê. When you know "
         "the word you can say the whole word instead of a letter; a wrong word costs a life. With no life left you are out.")
ANSWER = ('Answer with ONE JSON object: {"letter": "<one letter nobody has said yet, or the whole word>", "say": "<one short sentence, in '
          'French, may be empty; it is heard once your letter is shown>"}')
TRIES = 6


def bare(word: str) -> str:
    """The word as its letters are looked for: capitals, no accent."""
    return plain(word).upper()


def shown(word: str, letters) -> List[Optional[str]]:
    return [letter if letter in letters else None for letter in bare(word)]


def fits(word: str, places: List[Optional[str]], letters) -> bool:
    """Could this word be the secret, from what everybody sees?"""
    return len(word) == len(places) and all(c == p if p else c not in letters for c, p in zip(word, places))


def think(words: List[str], places: List[Optional[str]], letters, tried) -> str:
    """The clever program: the letter most of these words still have, the frequent words counting more."""
    could = [(rank, word) for rank, word in enumerate(map(bare, words))
             if len(word) == len(places) and word not in tried and fits(word, places, letters)]
    if len(could) == 1:
        return words[could[0][0]]
    count: Counter = Counter()
    for rank, word in could:
        for letter in set(word) - set(letters):
            count[letter] += 1 / (rank + 500)
    return max(count, key=count.get) if count else next(letter for letter in USUAL if letter not in letters)


class Eclipse(Together):
    programs = ("clever", "simple")

    def __init__(self, archive: Archive, ask_for: Callable = agents.run_command, pause: float = PAUSE,
                 new_crowd: Callable[[], Crowd] = lambda: Crowd(label=str), rng: Optional[random.Random] = None,
                 lexicon: Optional[Lexicon] = None):
        self.archive, self.rng, self.lexicon = archive, rng or random.Random(), lexicon or french()
        self.secrets = [w for w in (self.lexicon.words[s] for s in self.lexicon.secrets) if len(bare(w)) >= SHORTEST]
        super().__init__(ask_for, pause, new_crowd)

    def _start(self) -> None:
        self.letters: Dict[str, Optional[int]] = {}      # letter said -> the seat that found it, None if it is nowhere
        self.tried: Dict[str, str] = {}                  # whole words said, and wrong
        self.found_by: Optional[int] = None              # who said the whole word
        self.lives = [LIVES[len(self.seats)]] * len(self.seats) if self.seats else []
        if self.seats:
            recent = {game["secret"] for game in self.archive.games[-RECENT:]}
            self.secret = self.chosen or self.rng.choice([w for w in self.secrets if w not in recent] or self.secrets)

    def _read_secret(self, text: object) -> str:
        form = self.lexicon.read(text)[1]
        if len(bare(form)) < 3:
            raise IllegalMove("this word is too short")
        return form

    def _places(self) -> List[Optional[str]]:
        return shown(self.secret, self.letters)

    def over(self) -> Optional[str]:
        if not self.seats or not self.turns:
            return None
        return "won" if self.found_by is not None or None not in self._places() else None if any(self.lives) else "lost"

    def _alive(self, seat: int) -> bool:
        return self.lives[seat] > 0

    def _word_seen(self) -> List[Dict]:
        """One entry a letter: what it is and who found it. The accents show with the letter; at the end, everything does."""
        if not self.seats:
            return []
        return [{"letter": letter.upper() if place or self.over() else None, "by": self.letters[place] if place else self.found_by}
                for letter, place in zip(self.secret, self._places())]

    def snapshot(self) -> Dict:
        with self.changed:
            over = self.over()
            return {"revision": self.revision, "game": self.game, "turn": len(self.turns), "over": over, "error": self.error,
                    "seats": [{**seat, "lives": lives} for seat, lives in zip(self._seats_seen(), self.lives)],
                    "lives_max": LIVES.get(len(self.seats), 0), "word": self._word_seen(), "letters": self.letters,
                    "last": self.turns[-1] if self.turns else [], "secret": self.secret if over else None, "chosen": bool(self.chosen),
                    "chat": self.crowd.seen(time.monotonic()) if self.crowd else None}

    def _text_for(self, seat: int) -> str:
        lines = [RULES, "", f"You are {self.seats[seat]['name']}. Turn {len(self.turns) + 1}. Your lives: {self.lives[seat]}."]
        if len(self.seats) > 1:
            lines.append(f"{self.seats[1 - seat]['name']} (lives: {self.lives[1 - seat]}) looks for the same word: each of you chooses without "
                         "knowing the other's letter, then both are shown.")
        if self.chosen:
            lines.append("Somebody chose this word for you: it can also be a feminine, a plural or a form of a verb.")
        word = [entry["letter"] or "_" for entry in self._word_seen()]
        lines += ["", f"The word, {len(word)} letters: {' '.join(word)}"]
        lines.append(f"Letters that are nowhere: {' '.join(sorted(l for l, by in self.letters.items() if by is None)) or 'none yet'}")
        lines.append(f"Letters nobody has said: {' '.join(l for l in ALPHABET if l not in self.letters)}")
        if self.told:
            lines += ["", "So far:"] + self.told
        if self.over():
            lines += ["", f"The secret was: {self.secret}"]
        return "\n".join(lines)

    def _read(self, text: object) -> str:
        return self._new_choice(text, self._places(), dict(self.letters), self.tried)

    def _read_chat(self, text: object) -> str:
        if len(str(text or "").strip()) != 1:
            raise IllegalMove("the chat says one letter")
        return self._read(text)

    def _new_choice(self, text: object, places: List[Optional[str]], letters, tried) -> str:
        """A letter, or a whole word as the dictionary spells it."""
        letter = bare(str(text or "").strip())
        if len(letter) == 1 and letter in ALPHABET:
            if letter in letters:
                raise IllegalMove(f"{letter} has already been said")
            return letter
        form = self.lexicon.read(text)[1]
        if bare(form) in tried:
            raise IllegalMove(f"{form} has already been said")
        if not fits(bare(form), places, letters):
            raise IllegalMove(f"{form} does not fit the letters shown")
        return form

    def _chat_choice(self) -> str:
        return self.crowd.time_up()

    def _play(self, choices: List[Optional[str]]) -> List[str]:
        word, facts = bare(self.secret), []
        for seat, choice in enumerate(choices):
            if not choice:
                facts.append("said nothing")
                continue
            if len(choice) > 1:
                right = bare(choice) == word
                fact = f"said the word {choice}: " + ("RIGHT" if right else "WRONG")
                if right and self.found_by is None:
                    self.found_by = seat
                elif not right:
                    self.tried[bare(choice)] = choice
            else:
                right = choice in word
                fact = f"said {choice}: " + (f"{word.count(choice)} in the word" if right else "nowhere")
                self.letters.setdefault(choice, seat if right else None)      # both said it: the first seat signs
            if not right:
                self.lives[seat] -= 1
                fact += "" if self.lives[seat] else ", and is OUT"
            facts.append(fact)
        return facts

    def _keep(self) -> None:
        self.archive.add({"date": datetime.now().isoformat(timespec="seconds"), "players": [s["name"] for s in self.seats],
                          "kinds": [s["kind"] for s in self.seats], "result": self.over(), "secret": self.secret, "chosen": bool(self.chosen), "lives": self.lives,
                          "turns": self.turns, "told": self.told})

    def _thinker(self, kind: str, seat: int) -> Callable:
        places, letters, tried, text = self._places(), dict(self.letters), dict(self.tried), self._text_for(seat)
        words = list(self.lexicon.forms) if self.chosen else self.lexicon.words
        if kind == "clever" or (kind == "simple" and random.random() < 0.5):
            return lambda: (self._new_choice(think(words, places, letters, tried), places, letters, tried), "")
        if kind == "simple":
            return lambda: (random.choice([letter for letter in USUAL if letter not in letters][:6]), "")
        return lambda: agents.ask_cell(self.ask_for(kind), f"{text}\n\n{ANSWER}",
                                       lambda choice: self._new_choice(choice, places, letters, tried), ANSWER, key="letter", tries=TRIES)
