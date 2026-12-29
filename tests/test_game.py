import random
import time

import pytest

from asterism import agents, computer
from asterism.archive import Archive
from asterism.constellation import constellation
from asterism.rules import LETTERS, IllegalMove, as_text, is_draw, legal_columns, play, read_cell, winner, winning_lines
from asterism.server import make_server
from asterism.table import Refused, Table


def game(text):
    moves = ()
    for char in text:
        moves = play(moves, int(char) - 1)
    return moves


@pytest.mark.parametrize("text, cells", [
    ("1122334", ((0, 0), (1, 0), (2, 0), (3, 0))),
    ("1212121", ((0, 0), (0, 1), (0, 2), (0, 3))),
    ("12233434464", ((0, 0), (1, 1), (2, 2), (3, 3))),
    ("76655454424", ((3, 3), (4, 2), (5, 1), (6, 0))),
])
def test_four_in_every_direction_wins(text, cells):
    assert winning_lines(game(text)) == (cells,)
    assert winner(game(text)) == 0
    assert legal_columns(game(text)) == ()
    assert winner(game(text[:-1])) is None


def test_three_across_the_edge_is_not_a_line():
    assert winner(game("5162733")) is None


def test_a_full_column_and_nonsense_are_refused():
    for bad in (0, 7, -1, "3", None, True):
        with pytest.raises(IllegalMove):
            play(game("111111"), bad)


@pytest.mark.parametrize("text, column", [("D3", 3), ("d3", 3), (" d 3 ", 3), ("D", 3), ("a1", 0), ("G1", 6)])
def test_a_cell_is_read_as_people_write_it(text, column):
    assert read_cell(text, game("44")) == column


@pytest.mark.parametrize("text, reason", [
    ("D1", "lands on D3, not D1"), ("A2", "lands on A1"), ("G", "column G is full"), ("H1", "not a cell"),
    ("A7", "not a cell"), ("A0", "not a cell"), ("4", "not a cell"), ("DD", "not a cell"), ("bad", "not a cell"),
    ("", "not a cell"), (None, "not a cell"), (3, "not a cell")])
def test_a_cell_that_cannot_be_played_says_why(text, reason):
    with pytest.raises(IllegalMove, match=reason):
        read_cell(text, game("44777777"))


def test_two_tables_never_share_a_port(tmp_path):
    first = make_server(table(tmp_path), 0)
    try:
        with pytest.raises(OSError):
            make_server(table(tmp_path), first.server_port)
    finally:
        first.server_close()


def test_a_full_board_without_a_line_is_a_draw():
    rng = random.Random(3)
    for _ in range(5000):
        moves = ()
        while legal_columns(moves):
            moves = play(moves, rng.choice(legal_columns(moves)))
        if winner(moves) is None:
            break
    assert len(moves) == 42 and is_draw(moves)


def test_winning_cells_agree_with_the_rules():
    rng = random.Random(1)
    for _ in range(400):
        moves = ()
        while legal_columns(moves):
            mine, everything = computer.bitboards(moves)
            playable = (everything + computer.BOTTOM) & computer.FULL
            wins = computer.winning_cells(mine, everything) & playable
            for column in legal_columns(moves):
                assert bool(wins & computer.COLUMN[column]) == (winner(play(moves, column)) is not None)
            moves = play(moves, rng.choice(legal_columns(moves)))


@pytest.mark.parametrize("level", ["normal", "hard"])
def test_the_computer_wins_at_once_and_blocks(level):
    assert computer.choose(game("112233"), level) == 3
    assert computer.choose(game("11223"), level) == 3


def exact(moves):
    """1, 0 or -1 for the player to move, by trying everything."""
    if winner(moves) is not None:
        return -1
    return max((-exact(play(moves, c)) for c in legal_columns(moves)), default=0)


def test_the_search_finds_the_exact_result_of_endgames():
    rng, seen = random.Random(5), {-1: 0, 0: 0, 1: 0}
    while min(seen.values()) < 10:
        moves = ()
        while len(moves) < 35 and legal_columns(moves):
            safe = [c for c in legal_columns(moves) if winner(play(moves, c)) is None]
            if not safe:
                break
            moves = play(moves, rng.choice(safe))
        if len(moves) < 35 or len(legal_columns(moves)) < 2:
            continue
        column, score = computer._best(moves, 7, time.monotonic() + 30, rng)
        truth = exact(moves)
        assert (score > 0) - (score < 0) == truth == -exact(play(moves, column))
        seen[truth] += 1


def test_hard_beats_a_random_player_from_either_side(monkeypatch):
    monkeypatch.setitem(computer.SECONDS, "hard", 0.1)
    for seed in range(6):
        rng, moves = random.Random(seed), ()
        while legal_columns(moves):
            hard = len(moves) % 2 == seed % 2
            moves = play(moves, computer.choose(moves, "hard", rng) if hard else rng.choice(legal_columns(moves)))
        assert winner(moves) == seed % 2


def test_a_constellation_holds_every_star_of_the_winner_in_one_piece():
    figure = constellation(game("4433225"))
    assert figure["bright"] == 3 and len(figure["edges"]) == len(figure["stars"]) - 1
    reached = {0}
    for _ in figure["edges"]:
        reached |= {x for e in figure["edges"] if reached & set(e) for x in e}
    assert reached == set(range(4))


def test_the_text_for_an_ai_is_the_board_only():
    text = as_text(game("44"))
    assert "2  . . . O . . ." in text and "1  . . . X . . .\n   A B C D E F G" in text
    assert "Playable cells: A1 B1 C1 D3 E1 F1 G1" in text and "Moves so far: D1 D2" in text


def table(tmp_path, answers=None):
    replies = iter(answers or [])
    return Table(Archive(tmp_path / "games.json"), ask_for=lambda kind: lambda prompt: next(replies), pause=0)


def until(condition):
    end = time.monotonic() + 5
    while not condition():
        assert time.monotonic() < end, "never happened"
        time.sleep(0.01)


def humans(kind="human"):
    return [{"kind": "human", "name": "A"}, {"kind": kind, "name": "B"}]


def test_a_won_game_is_kept_named_and_the_rematch_changes_who_begins(tmp_path):
    t = table(tmp_path)
    t.new(humans())
    for column in game("1122334"):
        t.act(LETTERS[column], len(t.moves))
    assert t.won_by() == 0
    t.christen("Le Seuil")
    with pytest.raises(Refused):
        t.christen("Autre")
    sky = Archive(tmp_path / "games.json").sky()
    assert (sky[0]["name"], sky[0]["winner"]) == ("Le Seuil", "A")
    t.rematch()
    assert t.turn() == 1
    for column in game("1122334"):
        t.act(LETTERS[column], len(t.moves))
    assert t.won_by() == 1 and t.archive.sky()[1]["winner"] == "B"


def test_a_late_click_plays_nothing(tmp_path):
    t = table(tmp_path)
    t.new(humans())
    t.act("D1", 0)
    with pytest.raises(Refused):
        t.act("D1", 0)
    assert t.moves == (3,)


def test_nobody_plays_for_a_guest(tmp_path):
    t = table(tmp_path)
    t.new(humans("guest"))
    token = t.join("Invitee")
    with pytest.raises(Refused):
        t.act("A1", 0, token)
    t.act("D1", 0)
    for wrong in ("", "nope"):
        with pytest.raises(Refused):
            t.act("D2", 1, wrong)
    t.act("D2", 1, token, "salut")
    assert t.moves == (3, 3) and t.snapshot()["seats"][1]["say"] == "salut"
    assert "token" not in str(t.snapshot())
    with pytest.raises(Refused):
        t.join("Une autre")


def test_the_computer_answers(tmp_path):
    t = table(tmp_path)
    t.new(humans("normal"))
    t.act("D1", 0)
    until(lambda: len(t.moves) == 2)
    assert t.turn() == 0


def test_an_agent_plays_speaks_and_is_asked_again(tmp_path):
    t = table(tmp_path, ["je ne sais pas", '{"cell": "D9"}', 'Voila : {"cell": "D1", "say": "Au centre."}'])
    t.new(humans("claude"))
    t.act("A1", 0)
    until(lambda: len(t.moves) == 2)
    assert t.moves == (0, 3) and t.snapshot()["seats"][1]["say"] == "Au centre."


def test_an_agent_that_fails_says_so_and_no_move_is_invented(tmp_path):
    t = table(tmp_path, ["non"] * agents.TRIES + ['{"cell": "A2"}'])
    t.new(humans("claude"))
    t.act("A1", 0)
    until(lambda: t.error)
    assert t.moves == (0,)
    t.retry()
    until(lambda: len(t.moves) == 2)
    assert t.moves == (0, 0) and not t.error


def test_an_agent_names_its_constellation(tmp_path):
    t = table(tmp_path, ['{"cell": "G"}'] * 4 + ['{"name": "La Colonne"}'])
    t.new(humans("claude"))
    for index, column in enumerate((0, 1, 0, 1)):
        until(lambda: len(t.moves) == 2 * index)
        t.act(LETTERS[column], 2 * index)
    until(lambda: t.name)
    assert t.won_by() == 1 and t.archive.sky()[0]["name"] == "La Colonne"
