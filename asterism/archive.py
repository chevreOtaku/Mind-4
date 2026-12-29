"""The finished games, in one JSON file. The sky is COMPUTED from their moves, never stored apart."""

import json
import os
from pathlib import Path
from typing import Dict, List

from asterism.constellation import constellation


class Archive:
    def __init__(self, path: Path):
        self.path = path
        self.games: List[Dict] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        draft = self.path.with_suffix(".tmp")
        draft.write_text(json.dumps(self.games, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(draft, self.path)

    def add(self, game: Dict) -> None:
        self.games.append(game)
        self._save()

    def name_last(self, name: str) -> None:
        self.games[-1]["name"] = name
        self._save()

    def sky(self) -> List[Dict]:
        return [{"name": g["name"], "winner": g["players"][g["winner"]], "side": g["winner"], "date": g["date"],
                 "moves": len(g["moves"]), **constellation(tuple(g["moves"]))}
                for g in self.games if g["winner"] is not None]
