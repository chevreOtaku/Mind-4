"""The local server, standard library only.

    GET  /api/state?since=<revision>   the table; with `since`, answers when something changes (20 s at most)
    GET  /api/sky                      every constellation won
    GET  /api/view                     the same as state, plus the board as text (guest, with its token)
    POST /api/new      {"seats": [{"kind", "name"}, {"kind", "name"}]}
    POST /api/rematch  {}
    POST /api/join     {"name"}        -> {"token"}
    POST /api/play     {"cell": "D3" or "D", "turn": moves seen, "say"?}
    POST /api/name     {"name"}
    POST /api/chat     {"user", "text", "host"?: true}   -> {"result"}   one message of a chat that holds a seat
    POST /api/retry    {}

The minesweeper, Hidden Sun and Eclipse are three more tables: the same paths under /api/mines/, /api/sun/ and /api/eclipse/ (no
sky, no name; `turn` = turns seen; one or two seats). `cell` is a word for Hidden Sun, a letter or the word for Eclipse. In both, `new` also takes "secret": the word to
find, when somebody chooses it.

A chat is plugged in by a program of yours that forwards each message. It alone knows who the host is (`host`), and the
`user` it gives is shown on screen: give a nickname already checked, never raw text.

A guest sends `Authorization: Bearer <token>`. Only this computer is served, and a page of another site is refused: a
POST can start an AI that costs something.
"""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, Optional
from urllib.parse import parse_qs, urlparse

from mind4.rules import IllegalMove
from mind4.room import Refused, Room
from mind4.table import Table
from mind4.together import Together

WEB = Path(__file__).parent / "web"
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".woff2": "font/woff2", ".ttf": "font/ttf", ".svg": "image/svg+xml"}
LONG_POLL = 20.0
BODY_MAX = 20_000


def answer(table: Room, method: str, path: str, query: dict, body: dict, token: str):
    """The whole API of one table, without the network: (status, JSON)."""
    if path in ("/api/sky", "/api/name") and not isinstance(table, Table):
        return 404, {"error": "no such path"}
    if (method, path) == ("GET", "/api/state"):
        return 200, table.wait(int(query["since"][0]), LONG_POLL) if "since" in query else table.snapshot()
    if (method, path) == ("GET", "/api/sky"):
        with table.changed:
            return 200, {"sky": table.archive.sky()}
    if (method, path) == ("GET", "/api/view"):
        return 200, table.view(token)
    if (method, path) == ("POST", "/api/join"):
        return 200, {"token": table.join(body.get("name"))}
    if (method, path) == ("POST", "/api/chat"):
        return 200, {"result": table.chat(body.get("user"), body.get("text"), body.get("host") is True)}
    if method == "POST" and path == "/api/play":
        table.act(body.get("cell"), body.get("turn"), token, body.get("say"))
    elif method == "POST" and path == "/api/new":
        if body.get("secret") and not isinstance(table, Together):
            raise Refused(400, "this game hides no word")
        table.new(body.get("seats"), *([body["secret"]] if body.get("secret") else []))
    elif method == "POST" and path == "/api/rematch":
        table.rematch()
    elif method == "POST" and path == "/api/name":
        table.christen(body.get("name"), token)
    elif method == "POST" and path == "/api/retry":
        table.retry()
    else:
        return 404, {"error": "no such path"}
    return 200, table.snapshot()


def make_server(table: Table, port: int, others: Optional[Dict[str, Room]] = None) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, status: int, kind: str, data: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(data)

        def _json(self, status: int, data: dict) -> None:
            self._send(status, "application/json; charset=utf-8", json.dumps(data, ensure_ascii=False).encode("utf-8"))

        def _is_local(self) -> bool:
            hosts = {f"{name}:{self.server.server_port}" for name in ("127.0.0.1", "localhost")}
            origin = self.headers.get("Origin")
            return self.headers.get("Host") in hosts and (origin is None or urlparse(origin).netloc in hosts)

        def _body(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            if length > BODY_MAX:
                raise ValueError("body too long")
            data = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(data, dict):
                raise ValueError("the body must be a JSON object")
            return data

        def _api(self, method: str) -> None:
            url = urlparse(self.path)
            token = (self.headers.get("Authorization") or "").replace("Bearer ", "", 1)
            try:
                body = self._body() if method == "POST" else {}
                room, path = table, url.path
                for root, other in (others or {}).items():
                    if path.startswith(root):
                        room, path = other, "/api/" + path[len(root):]
                self._json(*answer(room, method, path, parse_qs(url.query), body, token))
            except Refused as refusal:
                self._json(refusal.status, {"error": str(refusal)})
            except (IllegalMove, ValueError) as error:
                self._json(400, {"error": str(error)})

        def _file(self) -> None:
            path = (WEB / (urlparse(self.path).path.lstrip("/") or "index.html")).resolve()
            if WEB.resolve() not in path.parents or not path.is_file() or path.suffix not in TYPES:
                return self._json(404, {"error": "no such file"})
            self._send(200, TYPES[path.suffix], path.read_bytes())

        def _serve(self, method: str) -> None:
            if not self._is_local():
                return self._json(403, {"error": "this table is local"})
            try:
                self._api(method) if self.path.startswith("/api/") else self._file()
            except ConnectionError:
                pass  # the page was closed while it waited: nobody is left to answer

        def do_GET(self):
            self._serve("GET")

        def do_POST(self):
            self._serve("POST")

    class Server(ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = os.name != "nt"   # on Windows it would let two tables share one port, silently

    return Server(("127.0.0.1", port), Handler)
