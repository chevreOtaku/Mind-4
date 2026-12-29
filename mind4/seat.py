"""A guest AI's seat, one command at a time:

    python -m mind4.seat join Claude             take the free guest seat
    python -m mind4.seat wait --as Claude        wait for your turn, then read the board
    python -m mind4.seat play D3 "Bonjour" --as Claude
    python -m mind4.seat name "Le Cerf-volant" --as Claude     if you won

Add `--game mines` to each command for the minesweeper (nothing to name there).
"""

import argparse
import json
import re
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

BASE = "http://127.0.0.1:8790"
MINES = "/api/mines/"


def _store(name: str, game: str) -> Path:
    return Path(tempfile.gettempdir()) / f"mind4-seat-{game}-{re.sub(r'[^A-Za-z0-9_-]', '_', name)}.json"


def call(base: str, path: str, body: Optional[dict] = None, token: str = "") -> dict:
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(base + path, data=data, headers={"Content-Type": "application/json"})
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=60) as reply:
            return json.loads(reply.read())
    except urllib.error.HTTPError as error:
        raise SystemExit(f"refused ({error.code}): {json.loads(error.read())['error']}")
    except urllib.error.URLError as error:
        raise SystemExit(f"no table at {base}: {error.reason}")


def wait_turn(base: str, token: str) -> str:
    view = call(base, "/api/view", token=token)
    while view["turn"] is not None and (view["turn"] != view["you"] or view["error"]):
        call(base, f"/api/state?since={view['revision']}")
        view = call(base, "/api/view", token=token)
    if view["draw"]:
        return "DRAW.\n\n" + view["text"]
    if view["winner"] is not None:
        won = view["winner"] == view["you"]
        return ("YOU WON: name your constellation." if won else "YOU LOST.") + "\n\n" + view["text"]
    return "YOUR TURN.\n\n" + view["text"]


def wait_choice(base: str, token: str) -> str:
    """The minesweeper: until there is a cell to choose."""
    view = call(base, MINES + "view", token=token)
    while view["over"] is None and not view["to_play"]:
        call(base, f"{MINES}state?since={view['revision']}")
        view = call(base, MINES + "view", token=token)
    return {"won": "THE PLATE IS CLEAR: WON.", "lost": "NO LIFE LEFT: LOST."}.get(view["over"], "CHOOSE A CELL.") + "\n\n" + view["text"]


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m mind4.seat", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("join", "wait", "play", "name"))
    parser.add_argument("words", nargs="*")
    parser.add_argument("--as", dest="name", default="Claude")
    parser.add_argument("--base", default=BASE)
    parser.add_argument("--game", choices=("stars", "mines"), default="stars")
    args = parser.parse_args()
    mines = args.game == "mines"
    api = MINES if mines else "/api/"
    sys.stdout.reconfigure(encoding="utf-8")
    if args.command == "join":
        name = " ".join(args.words) or args.name
        token = call(args.base, api + "join", {"name": name})["token"]
        _store(name, args.game).write_text(json.dumps({"token": token}))
        return print(f"seated as {name}")
    if not _store(args.name, args.game).exists():
        raise SystemExit(f"{args.name} has no seat: `join {args.name}` first")
    token = json.loads(_store(args.name, args.game).read_text())["token"]
    if args.command == "wait":
        return print((wait_choice if mines else wait_turn)(args.base, token))
    if args.command == "name":
        call(args.base, api + "name", {"name": " ".join(args.words)}, token)
        return print("named")
    if not args.words:
        raise SystemExit("play <cell, like D3> [what you say]")
    seen = call(args.base, api + "view", token=token)
    call(args.base, api + "play", {"cell": args.words[0], "turn": seen["turn"] if mines else len(seen["moves"]),
                                   "say": " ".join(args.words[1:])}, token)
    print("played")


if __name__ == "__main__":
    main()
