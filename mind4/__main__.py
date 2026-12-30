"""python -m mind4 [--port 8790] [--no-browser]"""

import argparse
import webbrowser
from pathlib import Path

from mind4.archive import Archive
from mind4.crowd import CHALLENGER_SECONDS, VOTE_SECONDS, Crowd
from mind4.eclipse import Eclipse
from mind4.minefield import Minefield
from mind4.mines import name_of
from mind4.seat import APIS
from mind4.server import make_server
from mind4.sun import HiddenSun
from mind4.table import Table

GAMES = Path(__file__).resolve().parents[1] / "data" / "games.json"


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m mind4")
    parser.add_argument("--port", type=int, default=8790)
    parser.add_argument("--games", type=Path, default=GAMES, help="where the finished games are kept; the other games' go beside, in mines.json, sun.json and eclipse.json")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--vote-seconds", type=float, default=VOTE_SECONDS)
    parser.add_argument("--challenger-seconds", type=float, default=CHALLENGER_SECONDS)
    args = parser.parse_args()
    url = f"http://127.0.0.1:{args.port}/"
    table = Table(Archive(args.games), new_crowd=lambda: Crowd(args.vote_seconds, args.challenger_seconds))
    mines = Minefield(Archive(args.games.with_name("mines.json")), new_crowd=lambda: Crowd(args.vote_seconds, label=name_of))
    sun = HiddenSun(Archive(args.games.with_name("sun.json")), new_crowd=lambda: Crowd(args.vote_seconds))
    eclipse = Eclipse(Archive(args.games.with_name("eclipse.json")), new_crowd=lambda: Crowd(args.vote_seconds, label=str))
    try:
        server = make_server(table, args.port, {APIS["mines"]: mines, APIS["sun"]: sun, APIS["eclipse"]: eclipse})
    except OSError as error:
        raise SystemExit(f"Le port {args.port} est deja pris ({error}).\n"
                         f"Le jeu tourne sans doute deja : ouvre {url} -- ou choisis un autre port avec --port.")
    print(f"Mind 4 : {url}\nDemineur : {url}mines.html\nSoleil cache : {url}sun.html\nEclipse (le pendu) : {url}eclipse.html\nOBS : la meme adresse avec ?stream a la fin\nCtrl+C pour fermer.", flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
