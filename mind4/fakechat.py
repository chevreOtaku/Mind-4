"""A made-up chat, to try the vote and the challenger with no stream:

    python -m mind4.fakechat
    python -m mind4.fakechat --game mines
    python -m mind4.fakechat --game sun
    python -m mind4.fakechat --game eclipse

Invented viewers vote and volunteer by themselves. What YOU type here is sent as the host: `!challenger 2`, `!vote`,
`!nom Le Cerf-volant`. (The other games have no host command: you play like anybody.)"""

import argparse
import random
import sys
import threading
import time

from mind4.eclipse import USUAL
from mind4.lexicon import french
from mind4.mines import GRID, name_of
from mind4.seat import APIS, BASE, call
from mind4.sun import explore

VIEWERS = ("Luciole", "Comete", "Pixel", "Marmotte", "Biscuit", "Nebula", "Tortue", "Cassis", "Orage", "Mirabelle",
           "Fennec", "Caramel")
NOISE = ("gg", "trop beau le ciel", "A9", "vas-y !", "lol")


def line_of(state: dict, rng: random.Random) -> str:
    """What a viewer types now, or nothing."""
    chat = state["chat"]
    if rng.random() < 0.06:
        return "!defi"
    if rng.random() < 0.12:
        return rng.choice(NOISE)
    open_columns = [c for c in range(7) if state["moves"].count(c) < 6]
    its_turn = state["turn"] is not None and state["seats"][state["turn"]]["kind"] == "chat"
    if not its_turn or not open_columns or (chat["duel"] and rng.random() < 0.7):
        return ""
    column = min(rng.choices(open_columns, k=2), key=lambda c: abs(c - 3))
    return "ABCDEFG"[column] + rng.choice(("", str(state["moves"].count(column) + 1)))


def mines_line(state: dict, rng: random.Random) -> str:
    """The viewers hesitate between a few cells, the same for all during a turn."""
    if rng.random() < 0.12:
        return rng.choice(NOISE)
    closed = [name_of(cell) for cell in GRID if name_of(cell) not in state["open"]]
    if state["over"] or not all(s["ready"] for s in state["seats"]) or not closed:
        return ""
    ideas = random.Random(f"{state['game']}-{state['turn']}").sample(closed, min(4, len(closed)))
    return rng.choices(ideas, weights=range(len(ideas), 0, -1))[0]


def sun_line(state: dict, rng: random.Random) -> str:
    if rng.random() < 0.12:
        return rng.choice(NOISE)
    if state["over"] or not all(s["ready"] for s in state["seats"]):
        return ""
    words = french()
    return explore(words, {words.read(g["word"])[0]: g["degrees"] for g in state["guesses"]}, state["hint"], rng)


def eclipse_line(state: dict, rng: random.Random) -> str:
    """The viewers want the usual letters, not all the same."""
    if rng.random() < 0.12:
        return rng.choice(NOISE)
    if state["over"] or not all(s["ready"] for s in state["seats"]):
        return ""
    ideas = [letter for letter in USUAL if letter not in state["letters"]][:5]
    return rng.choices(ideas, weights=range(len(ideas), 0, -1))[0].lower()


LINES = {"stars": line_of, "mines": mines_line, "sun": sun_line, "eclipse": eclipse_line}


def viewers(base: str, game: str, pace: float, rng: random.Random) -> None:
    api = APIS[game]
    while True:
        time.sleep(rng.uniform(0.3, 1.0) * pace)
        state, viewer = call(base, api + "state"), rng.choice(VIEWERS)
        text = LINES[game](state, rng) if state.get("chat") else ""
        if text:
            answer = call(base, api + "chat", {"user": viewer, "text": text})["result"]
            print(f"{viewer}: {text}   -> {answer}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m mind4.fakechat", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", default=BASE)
    parser.add_argument("--pace", type=float, default=1.0, help="2 = a chat twice as slow")
    parser.add_argument("--game", choices=tuple(APIS), default="stars")
    args = parser.parse_args()
    api = APIS[args.game]
    sys.stdout.reconfigure(encoding="utf-8")
    call(args.base, api + "state")
    print("Faux chat ouvert. Tape ta commande d'hote : !challenger 2, !vote, !nom ... (Ctrl+C pour fermer)")
    threading.Thread(target=viewers, args=(args.base, args.game, args.pace, random.Random()), daemon=True).start()
    try:
        for text in sys.stdin:
            if text.strip():
                print("  HOTE ->", call(args.base, api + "chat", {"user": "hote", "text": text, "host": True})["result"])
        threading.Event().wait()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
