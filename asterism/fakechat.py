"""A made-up chat, to try the vote and the challenger with no stream:

    python -m asterism.fakechat

Invented viewers vote and volunteer by themselves. What YOU type here is sent as the host: `!challenger 2`, `!vote`,
`!nom Le Cerf-volant`."""

import argparse
import random
import sys
import threading
import time

from asterism.seat import BASE, call

VIEWERS = ("Luciole", "Comete", "Pixel", "Marmotte", "Biscuit", "Nebula", "Tortue", "Cassis", "Orage", "Mirabelle",
           "Fennec", "Caramel")
NOISE = ("gg", "trop beau le ciel", "A9", "vas-y !", "lol")


def line_of(viewer: str, state: dict, rng: random.Random) -> str:
    """What this viewer types now, or nothing."""
    chat = state["chat"]
    if rng.random() < 0.06:
        return "!defi"
    if rng.random() < 0.12:
        return rng.choice(NOISE)
    open_columns = [c for c in range(7) if state["moves"].count(c) < 6]
    its_turn = state["turn"] is not None and state["seats"][state["turn"]]["kind"] == "chat"
    if not its_turn or not open_columns or (chat["duel"] and viewer != chat["challenger"] and rng.random() < 0.8):
        return ""
    column = min(rng.choices(open_columns, k=2), key=lambda c: abs(c - 3))
    return "ABCDEFG"[column] + rng.choice(("", str(state["moves"].count(column) + 1)))


def viewers(base: str, pace: float, rng: random.Random) -> None:
    while True:
        time.sleep(rng.uniform(0.3, 1.0) * pace)
        state, viewer = call(base, "/api/state"), rng.choice(VIEWERS)
        text = line_of(viewer, state, rng) if state.get("chat") else ""
        if text:
            answer = call(base, "/api/chat", {"user": viewer, "text": text})["result"]
            print(f"{viewer}: {text}   -> {answer}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m asterism.fakechat", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default=BASE)
    parser.add_argument("--pace", type=float, default=1.0, help="2 = a chat twice as slow")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    call(args.base, "/api/state")
    print("Faux chat ouvert. Tape ta commande d'hote : !challenger 2, !vote, !nom ... (Ctrl+C pour fermer)")
    threading.Thread(target=viewers, args=(args.base, args.pace, random.Random()), daemon=True).start()
    try:
        for text in sys.stdin:
            if text.strip():
                print("  HOTE ->", call(args.base, "/api/chat", {"user": "hote", "text": text, "host": True})["result"])
        threading.Event().wait()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
