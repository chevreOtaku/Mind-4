"""The words of Hidden Sun: which ones exist, and how close two of them are in MEANING. Standard library only.

A word is the number of its lemma ("sorcière" and "sorciers" both lead to "sorcier"), most frequent first."""

import gzip
import math
import re
import unicodedata
from array import array
from functools import lru_cache
from operator import mul
from pathlib import Path
from typing import List, Tuple

from mind4.rules import IllegalMove

FOLDER = Path(__file__).parent / "words"
WARM, COLDEST = 3000, -50        # the 3000 words closest to the secret are above 0 degrees
FOUND = 100


def plain(text: str) -> str:
    """Without accents nor capitals: how people type in a chat."""
    text = text.replace("œ", "oe").replace("Œ", "oe").replace("æ", "ae")
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))


class Lexicon:
    def __init__(self, folder: Path = FOLDER):
        lines = [line.split() for line in gzip.open(folder / "words.txt.gz", "rt", encoding="utf-8")]
        self.words = [line[0] for line in lines]
        self.forms = {word: number for number, word in enumerate(self.words)}   # "été" is the summer, before a form of "être"
        self.typed = {}
        for number, line in enumerate(lines):
            for form in line:
                self.forms.setdefault(form, number)
        for form, number in sorted(self.forms.items(), key=lambda item: item[1]):
            self.typed.setdefault(plain(form), form)
        numbers = array("b", (folder / "vectors.bin").read_bytes())
        size = len(numbers) // len(self.words)
        self.vectors = [numbers[i:i + size] for i in range(0, len(numbers), size)]
        self.secrets = [self.forms[word] for word in (folder / "secrets.txt").read_text(encoding="utf-8").split()]

    def read(self, text: object) -> Tuple[int, str]:
        """(the word, as the dictionary spells it). What comes out is ALWAYS the dictionary's: never what was typed."""
        word = re.sub(r"^(le |la |les |l'|un |une |des )", "", " ".join(str(text or "").split()).replace("’", "'").casefold())
        form = word if word in self.forms else self.typed.get(plain(word))
        if form is None:
            raise IllegalMove("this word is not in the dictionary of the game: one French word, noun, verb or adjective")
        return self.forms[form], form

    def nearest(self, word: int) -> List[int]:
        """Every word, the closest first; itself comes first."""
        mine = self.vectors[word]
        likeness = [sum(map(mul, mine, other)) for other in self.vectors]
        likeness[word] = max(likeness) + 1
        return sorted(range(len(likeness)), key=likeness.__getitem__, reverse=True)

    def ranks(self, secret: int) -> List[int]:
        """word -> its place among the closest to the secret: 0 for the secret itself, 1 for the closest word."""
        places = [0] * len(self.words)
        for place, word in enumerate(self.nearest(secret)):
            places[word] = place
        return places

    def degrees(self, rank: int) -> int:
        """100 for the secret, 0 for the 3000th closest, -50 for the furthest. Only the RANK counts, so every secret is as
        warm as another."""
        if rank >= WARM:
            return round(COLDEST * (rank - WARM) / (len(self.words) - 1 - WARM))
        return round(FOUND * (1 - math.log(rank + 1) / math.log(WARM + 1))) if rank else FOUND

    def temperatures(self, secret: int) -> List[int]:
        return [self.degrees(rank) for rank in self.ranks(secret)]


@lru_cache(maxsize=1)
def french() -> Lexicon:
    return Lexicon()
