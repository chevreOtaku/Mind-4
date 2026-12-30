import json
import random

import pytest

from mind4 import agents
from mind4.archive import Archive
from mind4.crowd import Crowd
from mind4.lexicon import FOLDER, FOUND, french
from mind4.room import Refused
from mind4.rules import IllegalMove
from mind4.sun import HINT_AT, TURNS, HiddenSun, explore, hint_of

WORDS = french()
FAR = [WORDS.words[i] for i in range(200, 400)]


def number(word):
    return WORDS.read(word)[0]


def sun(tmp_path, *kinds, secret="pirate", ask=None, vote=0.15):
    table = HiddenSun(Archive(tmp_path / "sun.json"), ask_for=lambda kind: ask, pause=0, new_crowd=lambda: Crowd(vote), rng=random.Random(3))
    table.new([{"kind": kind, "name": f"{kind}-{i}"} for i, kind in enumerate(kinds)])
    table._hide(number(secret), secret)
    return table


def until(table, true, seconds=8):
    with table.changed:
        assert table.changed.wait_for(true, timeout=seconds)


# ---- the words

@pytest.mark.parametrize("text, word, form", [("sorcière", "sorcier", "sorcière"), ("Lunettes", "lunette", "lunettes"), ("chateau", "château", "château"),
                                              ("la forêt", "forêt", "forêt"), ("  L'école ", "école", "école"), ("cœur", "coeur", "coeur"), ("OEUF", "oeuf", "oeuf"),
                                              ("été", "été", "été"), ("ete", "été", "été")])
def test_a_word_is_read_as_people_type_it(text, word, form):
    found, spelt = WORDS.read(text)
    assert (WORDS.words[found], spelt) == (word, form)


@pytest.mark.parametrize("text", ["", None, "la", "xyzzy", "bateau pirate", "<b>mer</b>", "mer!", 12])
def test_what_is_not_one_word_of_the_dictionary_is_refused(text):
    with pytest.raises(IllegalMove, match="dictionary"):
        WORDS.read(text)


def test_the_closer_the_meaning_the_hotter():
    for secret, hotter in (("pirate", "corsaire bateau perroquet fourchette"), ("plage", "sable vacances glace marteau"), ("fleur", "rose bouquet jardin moteur")):
        degrees = [WORDS.temperatures(number(secret))[number(word)] for word in [secret] + hotter.split()]
        assert degrees == sorted(degrees, reverse=True) and len(set(degrees)) == 5 and degrees[0] == FOUND


def test_only_the_secret_is_at_a_hundred_and_the_furthest_at_minus_fifty():
    degrees = WORDS.temperatures(number("pirate"))
    assert degrees.count(FOUND) == 1 and min(degrees) == -50 and 2800 < sum(d > 0 for d in degrees) < 3000


def test_a_word_of_the_dictionary_is_never_read_as_another():
    assert all(WORDS.read(word)[0] == i for i, word in enumerate(WORDS.words))


def test_every_secret_is_a_word_one_can_say():
    assert [WORDS.words[s] for s in WORDS.secrets] == (FOLDER / "secrets.txt").read_text(encoding="utf-8").split()
    assert len(WORDS.secrets) == len(set(WORDS.secrets)) > 300
    assert all(WORDS.read(WORDS.words[secret])[0] == secret for secret in WORDS.secrets)


# ---- the table

def test_nothing_shown_says_the_secret_before_the_end(tmp_path):
    table = sun(tmp_path, "human", "guest")
    token = table.join("Orion")
    for turn, word in enumerate(["mer", "corsaire"]):
        table.act(word, turn)
        table.act(["ciel", "terre"][turn], turn, token, "Je cherche")
        shown = json.dumps([table.snapshot(), table.view(token)], ensure_ascii=False)
        assert "pirate" not in shown and "corsaire" in shown or turn == 0
    table.act("pirates", 2)
    assert "pirate" not in json.dumps([table.snapshot(), table.view(token)], ensure_ascii=False), "chosen, not shown yet"
    table.act("lune", 2, token)
    assert table.over() == "won" and table.snapshot()["secret"] == "pirate" and "The secret was: pirate" in table.view(token)["text"]


def test_two_words_are_secret_then_shown_together(tmp_path):
    table = sun(tmp_path, "human", "guest")
    token = table.join("Orion")
    table.act("bateau", 0)
    seen = table.snapshot()
    assert seen["turn"] == 0 and seen["guesses"] == [] and [s["chose"] for s in seen["seats"]] == [True, False]
    assert "bateau" not in table.view(token)["text"]
    with pytest.raises(Refused):
        table.act("mer", 0)
    table.act("bateaux", 0, token, "Pareil !")
    guesses = table.snapshot()["guesses"]
    assert [(g["seat"], g["word"]) for g in guesses] == [(0, "bateau"), (1, "bateaux")] and guesses[0]["degrees"] == guesses[1]["degrees"]
    assert "Pareil !" in table.view(token)["text"]


def test_a_word_said_does_not_come_back_in_any_form(tmp_path):
    table = sun(tmp_path, "human")
    table.act("bateau", 0)
    for text in ("bateau", "Bateaux"):
        with pytest.raises(IllegalMove, match="already been said"):
            table.act(text, 1)
    assert len(table.turns) == 1


def test_a_word_sent_for_a_turn_already_played_is_refused(tmp_path):
    table = sun(tmp_path, "human")
    table.act("bateau", 0)
    with pytest.raises(Refused, match="changed"):
        table.act("mer", 0)
    assert len(table.turns) == 1


def test_the_place_of_a_word_is_told_when_it_is_among_the_closest(tmp_path):
    table = sun(tmp_path, "human")
    first, last, beyond = (WORDS.words[WORDS.nearest(number("pirate"))[place]] for place in (1, 1000, 1001))
    for turn, word in enumerate((first, last, beyond, "pirate")):
        table.act(word, turn)
    assert [g["rank"] for g in table.guesses] == [1, 1000, None, 0]
    text = table._text_for(0)
    assert f"{first} #1  (" in text and f"{last} #1000  (" in text and f"{beyond}  (" in text and "#0" not in text


def test_the_secret_in_another_form_is_found_and_the_game_is_kept(tmp_path):
    table = sun(tmp_path, "human", secret="sorcier")
    table.act("sorcière", 0)
    assert table.over() == "won"
    kept = Archive(tmp_path / "sun.json").games
    assert len(kept) == 1 and (kept[0]["secret"], kept[0]["result"], kept[0]["guesses"][0]["word"]) == ("sorcier", "won", "sorcière")


def test_letters_come_when_people_are_stuck_and_the_game_ends(tmp_path):
    table = sun(tmp_path, "human", secret="chat")
    hints = []
    for turn in range(TURNS):
        assert table.over() is None
        hints.append(table.snapshot()["hint"])
        table.act(FAR[turn], turn)
    assert hints[HINT_AT - 1] == "" and hints[HINT_AT] == "C _ _ _" and hints[15] == "C H _ _" and hints[20] == hints[39] == "C H A _"
    assert table.over() == "lost" and table.snapshot()["secret"] == "chat"


def test_the_hint_reaches_the_guest_and_never_gives_the_whole_word():
    assert hint_of("étoile", 10) == "É _ _ _ _ _" and hint_of("feu", 39) == "F E _"


def test_a_secret_does_not_come_back_soon(tmp_path):
    archive = Archive(tmp_path / "sun.json")
    names = [WORDS.words[s] for s in WORDS.secrets]
    archive.games = [{"secret": name} for name in names[:1] + names[2:150]]
    table = HiddenSun(archive, pause=0, rng=random.Random(1))
    for _ in range(12):
        table.new([{"kind": "human"}])
        assert WORDS.words[table.secret] not in {game["secret"] for game in archive.games}


# ---- the chat

def test_the_hottest_word_of_the_chat_is_played_under_its_author_s_name(tmp_path):
    table = sun(tmp_path, "chat", vote=0.4)
    assert table.chat("Luciole", "corsaire") == "heard: corsaire"
    for viewer in ("a", "b", "c"):
        table.chat(viewer, "fourchette")
    table.chat("Pixel", "bateau")
    assert table.chat("Pixel", "gg trop bien").startswith("refused")
    shown = table.snapshot()
    assert shown["chat"]["proposals"] == 5 and "corsaire" not in json.dumps(shown), "proposals stay hidden"
    until(table, lambda: table.turns)
    guess, = table.snapshot()["guesses"]
    assert (guess["word"], guess["by"]) == ("corsaire", "Luciole")


def test_only_the_last_word_of_a_viewer_counts_and_the_first_to_say_it_signs(tmp_path):
    table = sun(tmp_path, "chat", vote=0.4)
    table.chat("Luciole", "corsaire")
    table.chat("Luciole", "fourchette")
    table.chat("Pixel", "bateau")
    table.chat("Orage", "bateaux")
    until(table, lambda: table.turns)
    guess, = table.snapshot()["guesses"]
    assert (guess["word"], guess["by"]) == ("bateau", "Pixel")


def test_nobody_learns_the_chat_s_words_before_the_end_of_the_turn(tmp_path):
    table = sun(tmp_path, "guest", "chat", vote=0.3)
    token = table.join("Orion")
    table.chat("Luciole", "corsaire")
    assert "corsaire" not in json.dumps(table.view(token), ensure_ascii=False)
    table.act("mer", 0, token)
    until(table, lambda: table.turns)
    assert [g["word"] for g in table.guesses] == ["mer", "corsaire"]


# ---- those who play alone

def test_an_agent_reads_the_temperatures_and_never_the_secret(tmp_path):
    prompts, answers = [], iter(['{"word": "zzz"}', '{"word": "mer", "say": "Vers le large"}', '{"word": "Mer"}', '{"word": "pirates"}'])

    def ask(prompt):
        prompts.append(prompt)
        return next(answers)
    table = HiddenSun(Archive(tmp_path / "s.json"), ask_for=lambda kind: ask, pause=0.2, rng=random.Random(3))
    table.new([{"kind": "haiku", "name": "Haiku"}])
    with table.changed:
        table._hide(number("pirate"), "pirate")
    until(table, table.over)
    assert len(prompts) == 4 and "not in the dictionary" in prompts[1] and "already been said" in prompts[3]
    assert f"{table.degrees[number('mer')]}  mer #{table.ranks[number('mer')]}  (Haiku, turn 1)" in prompts[2] and "Vers le large" in prompts[2]
    assert not any("pirate" in prompt for prompt in prompts)


def test_an_agent_that_never_answers_well_stops_the_game_and_can_be_asked_again(tmp_path):
    asked = []
    table = sun(tmp_path, "haiku", ask=lambda prompt: asked.append(prompt) or "no")
    until(table, lambda: table.error)
    assert len(asked) == 6 and "6 answers" in table.error and not table.turns


def test_haiku_is_asked_by_its_name():
    assert agents.COMMANDS["haiku"][-2:] == ["--model", "haiku"] and "--model" not in agents.COMMANDS["claude"]


def test_the_program_plays_only_what_it_could_know():
    rng, secret = random.Random(5), number("bateau")
    degrees = WORDS.temperatures(secret)
    for _ in range(6):
        assert number(explore(WORDS, {number("navire"): degrees[number("navire")]}, "", rng)) in WORDS.nearest(number("navire"))[1:40]
    assert explore(WORDS, {}, "B _ _ _ _ _", rng)[0] == "b" and len(explore(WORDS, {}, "B _ _ _ _ _", rng)) == 6


def test_a_program_that_breaks_a_rule_says_so_instead_of_freezing_the_game(tmp_path, monkeypatch):
    monkeypatch.setattr("mind4.sun.explore", lambda *_: "zzz")
    table = sun(tmp_path, "explorer")
    until(table, lambda: table.error)
    assert "dictionary" in table.error and not table.turns


def test_the_program_ends_a_game_by_itself(tmp_path):
    table = sun(tmp_path, "explorer", "explorer")
    until(table, table.over, 60)
    assert len(table.turns) <= TURNS


# ---- a word somebody chose

def test_a_chosen_word_is_hidden_found_in_any_form_and_drawn_again_after(tmp_path):
    table = HiddenSun(Archive(tmp_path / "sun.json"), pause=0)
    table.new([{"kind": "guest"}], "sorciere")
    token = table.join("Orion")
    assert WORDS.words[table.secret] == "sorcier" and "sorci" not in str(table.snapshot()) + str(table.view(token))
    assert table.snapshot()["chosen"] and "chose this word" in table.view(token)["text"]
    table.act("sorcier", 0, token)
    assert table.over() == "won" and table.snapshot()["secret"] == "sorcière"
    table.rematch()
    assert WORDS.words[table.secret] != "sorcier" and not table.snapshot()["chosen"]


def test_a_bad_chosen_word_leaves_the_running_game_alone(tmp_path):
    table = sun(tmp_path, "human")
    table.act("bateau", 0)
    with pytest.raises(IllegalMove):
        table.new([{"kind": "human"}], "zzzz")
    assert len(table.turns) == 1 and table.game == 1


def test_only_the_games_that_hide_a_word_take_one(tmp_path):
    from mind4.minefield import Minefield
    from mind4.server import answer
    from mind4.table import Table
    for table in (Minefield(Archive(tmp_path / "m.json")), Table(Archive(tmp_path / "g.json"))):
        with pytest.raises(Refused, match="hides no word"):
            answer(table, "POST", "/api/new", {}, {"seats": [{"kind": "human"}] * 2, "secret": "mer"}, "")
        assert not table.seats
    table = HiddenSun(Archive(tmp_path / "sun.json"))
    status, state = answer(table, "POST", "/api/new", {}, {"seats": [{"kind": "human"}], "secret": "mer"}, "")
    assert status == 200 and state["chosen"] and table.form == "mer" and "mer" not in json.dumps(state)
