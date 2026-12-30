# The words of Hidden Sun

These files are not under the licence of the code. They are derived from two free works and shared under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

| file | derived from | changes |
|---|---|---|
| `words.txt.gz` | **Lexique 3.83**, B. New, C. Pallier and colleagues, <http://www.lexique.org>, CC BY-SA 4.0 | nouns, adjectives and verbs only, the rare ones and the vulgar or hateful ones left out |
| `vectors.bin` | **French word embeddings** (frWac, 500 dimensions, cbow and skip-gram), Jean-Philippe Fauconnier, 2015, <https://fauconnier.github.io/#data>, CC BY 3.0 | joined, reduced to 120 dimensions, one byte each |
| `secrets.txt` | chosen by hand from the first file | |

`tools/build_words.py` makes the first two again.
