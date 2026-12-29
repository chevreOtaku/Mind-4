"""python -m asterism [--port 8790] [--no-browser]"""

import argparse
import webbrowser
from pathlib import Path

from asterism.archive import Archive
from asterism.server import make_server
from asterism.table import Table

GAMES = Path(__file__).resolve().parents[1] / "data" / "games.json"


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m asterism")
    parser.add_argument("--port", type=int, default=8790)
    parser.add_argument("--games", type=Path, default=GAMES, help="where the finished games are kept")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    url = f"http://127.0.0.1:{args.port}/"
    try:
        server = make_server(Table(Archive(args.games)), args.port)
    except OSError as error:
        raise SystemExit(f"Le port {args.port} est deja pris ({error}).\n"
                         f"Le jeu tourne sans doute deja : ouvre {url} -- ou choisis un autre port avec --port.")
    print(f"Asterisme : {url}\nOBS       : {url}?stream\nCtrl+C pour fermer.", flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
