import time

import pytest

from asterism.archive import Archive
from asterism.crowd import VOLUNTEERS_MAX, Crowd
from asterism.table import Refused, Table


def test_the_most_wanted_column_wins():
    crowd = Crowd()
    for name, column in (("a", 1), ("b", 3), ("c", 3)):
        assert crowd.says(name, column, 10.0) is None
    assert crowd.tally() == {1: 1, 3: 2} and crowd.time_up() == 3


def test_one_viewer_has_one_vote_and_may_change_it():
    crowd = Crowd()
    for column in (1, 1, 1, 5):
        crowd.says("Lea", column, 0.0)
        crowd.says("LEA", column, 0.0)
    assert crowd.tally() == {5: 1}


def test_a_tie_goes_to_the_column_asked_first():
    crowd = Crowd()
    for name, column in (("a", 6), ("b", 2), ("c", 2), ("d", 6)):
        crowd.says(name, column, 0.0)
    assert crowd.time_up() == 6
    crowd.says("a", 2, 0.0), crowd.says("a", 6, 0.0)
    assert crowd.time_up() == 2, "who changed their mind twice goes to the back"


def test_the_vote_waits_for_its_first_voice_and_later_ones_do_not_extend_it():
    crowd = Crowd(vote_seconds=20)
    crowd.new_turn(100.0)
    assert crowd.ends is None
    crowd.says("a", 0, 130.0), crowd.says("b", 0, 145.0)
    assert crowd.ends == 150.0


def test_only_the_challenger_plays_and_a_silent_one_loses_one_move():
    crowd = Crowd(challenger_seconds=45)
    crowd.volunteer("Lea"), crowd.volunteer("Max")
    assert crowd.choose("2", 10.0) == "Max" and crowd.ends == 55.0
    assert crowd.says("Lea", 1, 11.0) is None and crowd.votes == {}
    assert crowd.says("max", 4, 12.0) == 4
    assert crowd.time_up() is None and crowd.says("Lea", 1, 56.0) is None and crowd.tally() == {1: 1}
    crowd.new_turn(80.0)
    assert crowd.duel and crowd.challenger == "Max" and crowd.ends == 125.0


def test_a_ticket_never_changes_hands_and_the_list_is_bounded():
    crowd = Crowd()
    assert [crowd.volunteer(n) for n in ("Lea", "Max", "lea", "Zoe")] == [1, 2, 1, 3]
    crowd.choose("1", 0.0)
    assert crowd.choose("1", 0.0) is None and crowd.challenger == "Lea"
    assert crowd.volunteer("LEA") is None
    assert crowd.choose("@zoe", 0.0) == "Zoe"
    for i in range(VOLUNTEERS_MAX + 5):
        crowd.volunteer(f"v{i}")
    assert len(crowd.volunteers) == VOLUNTEERS_MAX


def chat_table(tmp_path, vote=0.15, challenger=0.3, other="human", asked=None):
    def ask_for(kind):
        def ask(prompt):
            asked.append(prompt)
            time.sleep(0.3)
            return '{"cell": "G"}'
        return ask
    t = Table(Archive(tmp_path / "g.json"), ask_for=ask_for, pause=0, new_crowd=lambda: Crowd(vote, challenger))
    t.new([{"kind": "chat", "name": "Le chat"}, {"kind": other, "name": "B"}])
    return t


def until(condition):
    end = time.monotonic() + 5
    while not condition():
        assert time.monotonic() < end, "never happened"
        time.sleep(0.01)


def test_the_chat_votes_and_its_move_is_played_once(tmp_path):
    t = chat_table(tmp_path)
    time.sleep(0.4)
    assert t.moves == (), "nobody voted: no move is made up"
    assert t.chat("a", "D3").startswith("refused: a star dropped in D lands on D1")
    assert t.chat("a", "d1") == "vote for D1" and t.chat("b", "D") == "vote for D1" and t.chat("c", "a1") == "vote for A1"
    assert t.snapshot()["chat"]["votes"] == {"D": 2, "A": 1}
    until(lambda: t.moves)
    time.sleep(0.3)
    assert t.moves == (3,) and t.turn() == 1
    assert t.chat("a", "D2") == "ignored", "the other plays: a late vote counts for nothing"


def test_the_host_alone_commands(tmp_path):
    t = chat_table(tmp_path)
    assert t.chat("Lea", "!DÉFI") == "volunteer 1"
    t.chat("Lea", "!challenger 1")
    t.chat("the host", "!challenger Lea")
    assert t.crowd.challenger is None
    assert t.chat("x", "!challenger 9", host=True).startswith("refused")
    assert t.chat("x", "!challenger 1", host=True) == "challenger: Lea"
    assert t.snapshot()["seats"][0]["name"] == "Lea"
    assert t.chat("Max", "D1") == "ignored: the challenger plays"
    assert t.chat("Lea", "D1") == "played" and t.moves == (3,)


def test_a_silent_challenger_gives_the_move_to_the_vote_then_plays_again(tmp_path):
    t = chat_table(tmp_path)
    t.chat("Lea", "!defi"), t.chat("h", "!challenger Lea", host=True)
    until(lambda: not t.crowd.duel)
    assert t.moves == () and t.chat("Max", "A1") == "vote for A1"
    until(lambda: t.moves == (0,))
    t.act("B1", 1)
    assert t.chat("Max", "A2") == "ignored: the challenger plays"
    t.chat("h", "!vote", host=True)
    assert t.chat("Max", "A2") == "vote for A2" and t.snapshot()["seats"][0]["name"] == "Le chat"


def test_an_alarm_of_the_last_game_does_not_play_in_the_next(tmp_path):
    t = chat_table(tmp_path)
    t.chat("a", "D")
    t.new([{"kind": "chat", "name": "Le chat"}, {"kind": "human", "name": "B"}])
    time.sleep(0.4)
    assert t.moves == ()


def test_messages_never_make_the_other_ai_play_twice(tmp_path):
    asked = []
    t = chat_table(tmp_path, other="claude", asked=asked)
    t.chat("a", "D")
    until(lambda: asked)
    for i in range(10):
        t.chat(f"v{i}", "!defi")
    until(lambda: len(t.moves) == 2)
    time.sleep(0.4)
    assert len(asked) == 1 and t.moves == (3, 6)


def test_a_chat_that_wins_is_named_by_the_host(tmp_path):
    t = chat_table(tmp_path, vote=0.02)
    t.chat("Lea", "!defi"), t.chat("h", "!challenger 1", host=True)
    for turn in range(4):
        assert t.chat("Lea", "A") == "played"
        if turn < 3:
            t.act("B", 2 * turn + 1)
    t.chat("Lea", "!nom Du texte libre")
    assert t.name == ""
    with pytest.raises(Refused):
        t.christen("par la page")
    assert t.chat("h", "!nom La Tour", host=True) == "named: La Tour"
    assert t.archive.sky()[0]["winner"] == "Lea"
    t.rematch()
    assert t.crowd.challenger is None


def test_two_chats_or_no_chat_are_refused(tmp_path):
    t = chat_table(tmp_path)
    with pytest.raises(Refused):
        t.new([{"kind": "chat", "name": "a"}, {"kind": "chat", "name": "b"}])
    t.new([{"kind": "human", "name": "a"}, {"kind": "human", "name": "b"}])
    with pytest.raises(Refused):
        t.chat("a", "D1")
    assert t.snapshot()["chat"] is None


def test_the_host_does_not_name_the_constellation_of_the_other_player(tmp_path):
    t = chat_table(tmp_path)
    t.chat("Lea", "!defi"), t.chat("h", "!challenger 1", host=True)
    for turn, cell in enumerate(("A", "B", "A", "C")):
        t.chat("Lea", cell), t.act("G", 2 * turn + 1)
    assert t.won_by() == 1 and t.chat("h", "!nom Volé", host=True).startswith("refused") and t.name == ""
    t.christen("La sienne")
