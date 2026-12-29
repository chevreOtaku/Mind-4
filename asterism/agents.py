"""An AI asked from the command line (`claude -p`, on the user's own subscription), with NO tools, in an empty folder.
An answer that cannot be played is asked again with the reason; after that it FAILS -- no move is ever made up for it."""

import json
import shutil
import subprocess
import tempfile
from typing import Callable, List, Optional

from asterism.rules import Moves, as_text, legal_columns

SYSTEM = "You are a player in a board game. Answer with the JSON object asked for, nothing else."
COMMANDS = {"claude": ["claude", "-p", "--restricted", "--strict-mcp-config", "--output-format", "text",
                       "--system-prompt", SYSTEM, "--tools", ""]}
RULES = ("You are playing a four-in-a-row game: each player drops a star into one of 7 columns, 6 rows high; the first "
         "to align four of their own (horizontal, vertical or diagonal) wins.")
ANSWER = ('Answer with ONE JSON object: {"column": <1 to 7>, "say": "<one short sentence to your opponent, in French, '
          'may be empty>"}')
TRIES = 3


class AgentFailed(RuntimeError):
    pass


def run_command(kind: str, timeout: float = 180.0) -> Callable[[str], str]:
    def ask(prompt: str) -> str:
        command = COMMANDS[kind]
        program = shutil.which(command[0])
        if program is None:
            raise AgentFailed(f"`{command[0]}` is not installed")
        try:
            with tempfile.TemporaryDirectory(prefix="asterism-") as empty:
                done = subprocess.run([program] + command[1:], input=prompt, capture_output=True, text=True,
                                      encoding="utf-8", cwd=empty, timeout=timeout)
        except subprocess.TimeoutExpired as error:
            raise AgentFailed(f"no answer after {timeout:.0f} s") from error
        if done.returncode:
            raise AgentFailed((done.stderr or done.stdout).strip()[-300:] or f"exit code {done.returncode}")
        return done.stdout
    return ask


def parse(text: str) -> Optional[dict]:
    """The first complete JSON object of an answer."""
    decoder = json.JSONDecoder()
    for start in (i for i, char in enumerate(text) if char == "{"):
        try:
            data, _ = decoder.raw_decode(text, start)
        except ValueError:
            continue
        return data
    return None


def move_prompt(moves: Moves, talk: List[str]) -> str:
    sign, other = "XO"[len(moves) % 2], "OX"[len(moves) % 2]
    said = "\n\nSaid at the table:\n" + "\n".join(talk) if talk else ""
    return f"{RULES}\nYou are {sign}, your opponent is {other}. It is your turn.\n\n{as_text(moves)}{said}\n\n{ANSWER}"


def ask_move(ask: Callable[[str], str], moves: Moves, talk: List[str]):
    """(column 0-6, what it says)"""
    prompt = move_prompt(moves, talk)
    for _ in range(TRIES):
        reply = parse(ask(prompt)) or {}
        column = reply.get("column")
        if type(column) is int and column - 1 in legal_columns(moves):
            return column - 1, str(reply.get("say") or "")
        prompt += f"\n\nYour answer (column {column!r}) cannot be played. {ANSWER}"
    raise AgentFailed(f"{TRIES} answers that cannot be played")


def ask_name(ask: Callable[[str], str], moves: Moves) -> str:
    reply = parse(ask(f"{RULES}\nYou were {'XO'[(len(moves) - 1) % 2]} and you WON this game:\n\n{as_text(moves)}\n\nYour stars now form a "
                      "constellation that stays in the sky of the next games. Look at the shape your stars draw and "
                      'name it, in French, 2 to 4 words. Answer with ONE JSON object: {"name": "..."}')) or {}
    return str(reply.get("name") or "")
