"""Builds `mind4/words/` from free French data. Needs numpy; the game itself does not.

    python tools/build_words.py <folder> --excluded tools/excluded.txt

The folder holds three files (see mind4/words/LICENSE.md for where they come from):
    lex.tsv          Lexique 3.83
    lem500cbow.bin   frWac_no_postag_no_phrase_500_cbow_cut100
    lem500skip.bin   frWac_no_postag_no_phrase_500_skip_cut100

Words are lemmas (the entry of a dictionary), most frequent first; every inflected form leads to its lemma."""

import argparse
import csv
import gzip
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1] / "mind4" / "words"
DIMENSIONS, LENGTHS, RARE = 120, range(3, 15), 1.0      # RARE: per million words, in films or in books


def frequency(row: dict, column: str) -> float:
    return max(float(row[f"{column}films2"] or 0), float(row[f"{column}livres"] or 0))


def read_lexicon(path: Path, excluded: set):
    """lemma -> frequency, and form -> lemma (its noun first, else its most frequent reading)."""
    with open(path, encoding="utf-8") as file:
        rows = [r for r in csv.DictReader(file, delimiter="\t")
                if r["cgram"] in ("NOM", "ADJ", "VER") and r["ortho"].isalpha() and r["lemme"].isalpha()
                and len(r["lemme"]) in LENGTHS and r["lemme"] not in excluded and r["ortho"] not in excluded]
    lemmas, forms = {}, {}
    for r in rows:
        lemmas[r["lemme"]] = max(lemmas.get(r["lemme"], 0), frequency(r, "freqlem"))
        weight = frequency(r, "freq") * (3 if r["cgram"] == "NOM" else 1) + (0.01 if r["ortho"] == r["lemme"] else 0)
        if weight >= forms.get(r["ortho"], ("", -1))[1]:
            forms[r["ortho"]] = (r["lemme"], weight)
    return {lemma: f for lemma, f in lemmas.items() if f >= RARE}, {form: lemma for form, (lemma, _) in forms.items()}


def read_vectors(path: Path, wanted: set) -> dict:
    vectors = {}
    with open(path, "rb") as file:
        count, size = map(int, file.readline().split())
        for _ in range(count):
            word = b""
            while (char := file.read(1)) != b" ":
                word += char
            data, name = file.read(4 * size), word.decode("utf-8", "replace").strip()
            if name in wanted:
                vectors[name] = np.frombuffer(data, "<f4")
    return vectors


def unit(matrix):
    return matrix / np.linalg.norm(matrix, axis=1, keepdims=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--excluded", type=Path, required=True)
    args = parser.parse_args()
    lemmas, forms = read_lexicon(args.folder / "lex.tsv", set(args.excluded.read_text(encoding="utf-8").split()))
    models = [read_vectors(args.folder / name, set(lemmas)) for name in ("lem500cbow.bin", "lem500skip.bin")]
    words = sorted((w for w in lemmas if all(w in model for model in models)), key=lambda w: (-lemmas[w], w))
    parts = [np.stack([model[w] for w in words]) for model in models]
    joined = unit(np.hstack([unit(part - part.mean(0)) for part in parts]))
    left, strength, _ = np.linalg.svd(joined, full_matrices=False)
    small = unit(left[:, :DIMENSIONS] * strength[:DIMENSIONS])
    vectors = np.round(small * 127 / np.abs(small).max()).astype("i1")
    spelled = {w: [] for w in words}
    for form, lemma in sorted(forms.items()):
        if lemma in spelled and form != lemma:
            spelled[lemma].append(form)
    text = "\n".join(" ".join([w] + spelled[w]) for w in words)
    OUT.mkdir(exist_ok=True)
    (OUT / "words.txt.gz").write_bytes(gzip.compress(text.encode("utf-8"), mtime=0))
    (OUT / "vectors.bin").write_bytes(vectors.tobytes())
    print(f"{len(words)} words, {sum(map(len, spelled.values()))} other forms, {vectors.nbytes / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
