import random
import time
from itertools import combinations

import pytest

from mind4 import agents
from mind4.archive import Archive
from mind4.crowd import Crowd
from mind4.minefield import Minefield
from mind4.mines import AROUND, GRID, HOLE, HOLES, as_text, hide, is_clear, name_of, opened_by, read_cell, seen
from mind4.odds import odds, safest
from mind4.room import Refused
from mind4.rules import IllegalMove

CORNER = frozenset((c, r) for c in range(7, 9) for r in range(4, 9))        # H5 to I9: ten holes


def test_the_first_turn_is_safe_for_everybody_and_opens_an_area():
    for seed in range(200):
        rng = random.Random(seed)
        first = rng.sample(GRID, 2)
        holes = hide(first, rng)
        assert len(holes) == HOLES
        assert all(seen([cell], holes)[cell] == 0 and len(opened_by(cell, holes)) >= 4 for cell in first)


def test_an_area_opens_up_to_its_numbers_and_a_hole_opens_alone():
    opened = opened_by((0, 0), CORNER)
    known = seen(opened, CORNER)
    assert len(opened) == 71 and is_clear(opened, CORNER) and not opened & CORNER
    assert known[(6, 4)] == 2 and known[(6, 3)] == 1 and known[(8, 3)] == 2 and known[(6, 8)] == 2
    assert opened_by((7, 4), CORNER) == {(7, 4)} and seen([(7, 4)], CORNER) == {(7, 4): HOLE}
    assert opened_by((6, 4), CORNER) == {(6, 4)}
    assert not is_clear(opened - {(0, 0)}, CORNER)
    assert opened_by((0, 0), frozenset({(0, 0)})) == {(0, 0)}, "a hole with no other near is still a hole"


@pytest.mark.parametrize("text", ["D3", "d3", " d 3 "])
def test_a_cell_is_read_as_people_write_it(text):
    assert read_cell(text, ()) == (3, 2) and name_of((3, 2)) == "D3"


@pytest.mark.parametrize("text, reason", [("D3", "D3 is already open"), ("D", "not a cell"), ("J1", "not a cell"), ("A0", "not a cell"),
                                          ("A10", "not a cell"), ("", "not a cell"), (None, "not a cell"), (3, "not a cell")])
def test_a_cell_that_cannot_be_opened_says_why(text, reason):
    with pytest.raises(IllegalMove, match=reason):
        read_cell(text, {(3, 2)})


def test_the_text_for_an_ai_shows_what_is_open_and_nothing_else():
    text = as_text(seen([(7, 4), (6, 4)], CORNER))
    assert "5  # # # # # # 2 * #" in text and text.count("*") == 2 and "Black holes still hidden: 9" in text
    assert "G5" not in text and "H6" in text


def test_the_odds_agree_with_counting_every_arrangement():
    """A closed corner of 18 cells holding a few holes, the others already hit: small enough to try everything."""
    compared = 0
    for seed in range(120):
        rng = random.Random(seed)
        corner = [(c, r) for c, r in GRID if c < 3 and r < 6]
        outside = [cell for cell in GRID if cell not in corner]
        inside = rng.sample(corner, rng.randint(1, 4))
        holes = frozenset(inside + rng.sample(outside, HOLES - len(inside)))
        opened = set(outside)
        opened |= set(rng.sample([cell for cell in corner if cell not in holes], rng.randint(0, 3)))
        closed = [cell for cell in GRID if cell not in opened]
        known = seen(opened, holes)
        fits = [set(hidden) for hidden in combinations(closed, len(holes - opened))
                if all(value == HOLE or value == len((set(hidden) | (holes & opened)).intersection(AROUND[cell]))
                       for cell, value in known.items())]
        chance = odds(known)
        assert set(chance) == set(closed)
        for cell in closed:
            assert chance[cell] == pytest.approx(sum(cell in hidden for hidden in fits) / len(fits))
        compared += len({round(risk, 6) for risk in chance.values()} - {0.0, 1.0})
    assert compared > 100, "the games compared must hold real uncertainty"


def test_the_odds_of_a_whole_game_add_up_to_the_holes_left():
    for seed in range(40):
        rng = random.Random(seed)
        holes, opened = hide([(4, 4)], rng), set()
        while not is_clear(opened, holes):
            known = seen(opened, holes)
            if opened:
                assert sum(odds(known).values()) == pytest.approx(HOLES - len(opened & holes))
            opened |= opened_by(safest(known, rng) if opened else (4, 4), holes)


# ---- the table

def field(tmp_path, *kinds, answers=(), vote=0.15, holes=CORNER):
    replies = iter(answers)
    t = Minefield(Archive(tmp_path / "mines.json"), ask_for=lambda kind: lambda prompt: next(replies), pause=0,
                  new_crowd=lambda: Crowd(vote, label=name_of))
    t.new([{"kind": kind, "name": f"P{i}"} for i, kind in enumerate(kinds)])
    t.holes = holes
    return t


def until(condition):
    end = time.monotonic() + 5
    while not condition():
        assert time.monotonic() < end, "never happened"
        time.sleep(0.01)


def test_alone_one_hole_ends_the_game_and_shows_the_others(tmp_path):
    t = field(tmp_path, "human")
    t.act("G5", 0)
    assert t.snapshot()["open"] == {"G5": 2} and t.snapshot()["holes"] == []
    with pytest.raises(Refused):
        t.act("G6", 0)
    t.act("H5", 1)
    state = t.snapshot()
    assert state["over"] == "lost" and len(state["holes"]) == HOLES and state["open"]["H5"] == HOLE
    with pytest.raises(Refused):
        t.act("A1", 2)
    kept = Archive(tmp_path / "mines.json").games[0]
    assert kept["turns"] == [["G5"], ["H5"]] and kept["result"] == "lost" and len(kept["holes"]) == HOLES
    t.rematch()
    assert t.snapshot()["open"] == {} and t.lives == [1] and t.over() is None


def test_a_clear_plate_is_won(tmp_path):
    t = field(tmp_path, "human")
    t.act("A1", 0)
    assert t.over() == "won"


def test_two_choices_are_secret_then_open_together(tmp_path):
    t = field(tmp_path, "guest", "guest")
    one, two = t.join("One"), t.join("Two")
    t.act("G5", 0, one, "mon secret")
    everything = str(t.snapshot()) + str(t.view(two))
    assert t.snapshot()["seats"][0]["chose"] and t.snapshot()["open"] == {}
    assert "mon secret" not in everything and "G5'" not in everything
    with pytest.raises(Refused):
        t.act("G6", 0, one)
    t.act("H5", 0, two)
    state = t.snapshot()
    assert state["last"] == ["G5", "H5"] and [s["lives"] for s in state["seats"]] == [3, 2] and state["seats"][0]["say"] == "mon secret"
    text = t.view(two)["text"]
    assert "Turn 1: One opened G5 (2), Two opened H5 (BLACK HOLE)" in text and "One: mon secret" in text


def test_each_pays_for_their_own_holes_and_the_other_can_finish_alone(tmp_path):
    t = field(tmp_path, "human", "guest")
    token = t.join("Orion")
    for turn, (mine, theirs) in enumerate((("H5", "H5"), ("H6", "G6"), ("H7", "G7"))):
        t.act(mine, turn), t.act(theirs, turn, token)
    assert t.lives == [0, 2] and t.over() is None
    assert "P0 opened H7 (BLACK HOLE) and is OUT" in t.view(token)["text"] and "Your lives: 2" in t.view(token)["text"]
    with pytest.raises(Refused):
        t.act("G5", 3)
    t.act("A1", 3, token)
    assert t.over() == "won" and t.turns[-1] == [None, (0, 0)]


def test_the_game_is_lost_when_everybody_is_out(tmp_path):
    t = field(tmp_path, "human", "human")
    for turn, (one, two) in enumerate((("H5", "H6"), ("H7", "H8"))):
        t.act(one, turn), t.act(two, turn)
    assert t.lives == [1, 1] and t.over() is None
    t.act("H9", 2), t.act("H9", 2)
    assert t.lives == [0, 0] and t.over() == "lost"


def test_a_chat_with_no_life_left_is_not_waited_for(tmp_path):
    t = field(tmp_path, "human", "chat", vote=0.05)
    for turn, (mine, voted) in enumerate((("G5", "H5"), ("G6", "H6"), ("G7", "H7"))):
        t.chat("a", voted), t.act(mine, turn)
        until(lambda: len(t.turns) == turn + 1)
    assert t.lives == [3, 0] and t.chat("a", "A1") == "ignored"
    t.act("G8", 3)
    assert len(t.turns) == 4, "at once: there is no vote to wait for"


def test_nobody_chooses_before_every_seat_is_taken(tmp_path):
    t = field(tmp_path, "human", "guest")
    with pytest.raises(Refused):
        t.act("G5", 0)
    t.join("Orion")
    t.act("G5", 0)


def test_two_agents_are_asked_once_each(tmp_path):
    asked = []

    def ask_for(kind):
        def ask(prompt):
            asked.append(prompt)
            time.sleep(0.1 if len(asked) == 1 else 0.4)
            return '{"cell": "A1"}'
        return ask
    t = Minefield(Archive(tmp_path / "mines.json"), ask_for=ask_for, pause=0)
    t.new([{"kind": "claude", "name": "a"}, {"kind": "claude", "name": "b"}])
    until(lambda: t.turns)
    assert [("You are a" in p, "You are b" in p) for p in asked[:2]].count((True, True)) == 0
    assert len([p for p in asked if "Turn 1. " in p]) == 2


def test_nobody_chooses_for_a_guest(tmp_path):
    t = field(tmp_path, "guest")
    for token in ("", "nope"):
        with pytest.raises(Refused):
            t.act("A1", 0, token)
    token = t.join("Orion")
    t.act("G5", 0, token)
    assert token not in str(t.snapshot()) and t.turns == [[(6, 4)]]


def test_the_vote_and_the_player_open_together_and_she_never_reads_the_votes(tmp_path):
    t = field(tmp_path, "guest", "chat")
    assert t.chat("a", "A1") == "ignored", "her seat is still free"
    token = t.join("Orion")
    assert t.chat("a", "H5") == "vote for H5" and t.chat("b", "g6") == "vote for G6" and t.chat("c", "G6") == "vote for G6"
    assert t.chat("a", "gg").startswith("refused")
    assert t.snapshot()["chat"]["votes"] == {"H5": 1, "G6": 2} and "vote" not in str(t.view(token))
    time.sleep(0.3)
    assert t.turns == [], "the vote is over, but she has not chosen"
    assert t.chat("d", "G6") == "vote for G6"
    t.act("G5", 0, token)
    assert t.turns == [[(6, 4), (6, 5)]] and t.snapshot()["chat"]["votes"] == {}


def test_a_silent_chat_opens_nothing_and_does_not_block(tmp_path):
    t = field(tmp_path, "human", "chat")
    t.act("G5", 0)
    assert t.turns == []
    until(lambda: t.turns)
    assert t.turns == [[(6, 4), None]] and t.snapshot()["last"] == ["G5", None]
    time.sleep(0.3)
    assert len(t.turns) == 1, "an empty turn is never played"


def test_the_chat_alone_waits_for_a_voice(tmp_path):
    t = field(tmp_path, "chat")
    time.sleep(0.3)
    assert t.turns == []
    t.chat("a", "G5")
    until(lambda: t.turns)
    assert t.turns == [[(6, 4)]]


def test_an_alarm_of_the_last_game_opens_nothing_in_the_next(tmp_path):
    t = field(tmp_path, "human", "chat")
    t.chat("a", "G5")
    t.new([{"kind": "human", "name": "a"}, {"kind": "chat", "name": "b"}])
    t.act("G5", 0)
    armed = t.crowd.ends
    t._ring((1, 0))
    assert t.turns == [] and not t.vote_over and t.crowd.ends == armed


def test_the_programs_finish_a_game_by_themselves(tmp_path):
    t = field(tmp_path, "careful", "random", holes=frozenset())
    until(t.over)
    assert all(len(turn) == 2 for turn in t.turns)


def test_an_agent_is_asked_once_a_turn_and_again_when_it_answers_badly(tmp_path):
    t = field(tmp_path, "human", "claude", answers=["rien", '{"cell": "Z9"}', '{"cell": "G6", "say": "Doucement."}'] + ["non"] * 9)
    until(lambda: 1 in t.choices)
    assert t.snapshot()["seats"][1]["say"] == ""
    t.act("G5", 0)
    assert t.turns == [[(6, 4), (6, 5)]] and t.seats[1]["say"] == "Doucement."


def test_an_agent_that_fails_says_so_and_nothing_is_opened_for_it(tmp_path):
    t = field(tmp_path, "claude", answers=["non"] * agents.TRIES + ['{"cell": "A1"}'])
    until(lambda: t.error)
    assert t.turns == []
    t.retry()
    until(t.over)
    assert t.turns == [[(0, 0)]] and not t.error


def test_a_table_has_one_or_two_seats(tmp_path):
    t = field(tmp_path, "human")
    for kinds in ((), ("human",) * 3, ("chat", "chat"), ("hard",)):
        with pytest.raises(Refused):
            t.new([{"kind": kind, "name": ""} for kind in kinds])
