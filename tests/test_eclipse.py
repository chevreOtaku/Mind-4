import json
import random

import pytest

from mind4.archive import Archive
from mind4.crowd import Crowd
from mind4.eclipse import LIVES, SHORTEST, USUAL, Eclipse, bare, shown, think
from mind4.lexicon import french
from mind4.room import Refused
from mind4.rules import IllegalMove

WORDS = french()


def eclipse(tmp_path, *kinds, secret="fantôme", ask=None, vote=0.3, pause=0):
    table = Eclipse(Archive(tmp_path / "eclipse.json"), ask_for=lambda kind: ask, pause=pause, new_crowd=lambda: Crowd(vote, label=str), rng=random.Random(3))
    table.secrets = [secret]
    table.new([{"kind": kind, "name": f"{kind}-{i}"} for i, kind in enumerate(kinds)])
    return table


def until(table, true, seconds=10):
    with table.changed:
        assert table.changed.wait_for(true, timeout=seconds)


def say(table, *choices):
    for choice in choices:
        table.act(choice, len(table.turns))


def word(table):
    return "".join(entry["letter"] or "_" for entry in table.snapshot()["word"])


# ---- the rules

def test_a_letter_shows_every_place_where_it_stands_with_its_accents(tmp_path):
    table = eclipse(tmp_path, "human", secret="éléphant")
    assert word(table) == "________"
    say(table, "e")
    assert word(table) == "É_É_____" and table.lives == [7]
    say(table, "H", "t")
    assert word(table) == "É_É_H__T"


@pytest.mark.parametrize("text, reason", [("E", "E has already been said"), ("é", "E has already been said"), ("z", "Z has already been said"), ("", "dictionary"), (None, "dictionary"),
                                          ("3", "dictionary"), ("!", "dictionary"), ("xyzzyx", "dictionary"), ("maison", "does not fit"), ("chapeau", "does not fit")])
def test_what_cannot_be_said_costs_nothing_and_says_why(tmp_path, text, reason):
    table = eclipse(tmp_path, "human")
    say(table, "E", "Z")
    with pytest.raises(IllegalMove, match=reason):
        say(table, text)
    assert table.lives == [6] and len(table.turns) == 2


def test_a_word_that_ignores_a_letter_already_shown_elsewhere_does_not_fit(tmp_path):
    table = eclipse(tmp_path, "human", secret="maison")
    say(table, "n")
    with pytest.raises(IllegalMove, match="does not fit"):
        say(table, "nation")
    say(table, "maison")
    assert table.over() == "won"


def test_alone_seven_mistakes_are_a_total_eclipse(tmp_path):
    table = eclipse(tmp_path, "human")
    say(table, *"ZYXWVU")
    assert table.over() is None and table.lives == [1] and table.snapshot()["secret"] is None
    say(table, "K")
    shot = table.snapshot()
    assert (table.over(), shot["secret"], word(table)) == ("lost", "fantôme", "FANTÔME") and all(e["by"] is None for e in shot["word"])
    assert Archive(tmp_path / "eclipse.json").games[0]["result"] == "lost"


def test_the_last_letter_wins(tmp_path):
    table = eclipse(tmp_path, "human")
    say(table, *"FANTOM")
    assert table.over() is None
    say(table, "E")
    assert table.over() == "won" and table.lives == [7]


def test_a_wrong_word_costs_a_life_and_cannot_be_said_again(tmp_path):
    table = eclipse(tmp_path, "human", secret="mouton")
    say(table, "bouton")
    assert table.lives == [6] and table.over() is None and word(table) == "______"
    with pytest.raises(IllegalMove, match="already been said"):
        say(table, "Bouton")
    say(table, "mouton")
    assert table.over() == "won" and {e["by"] for e in table.snapshot()["word"]} == {0}


# ---- two on the same word

def test_two_letters_are_secret_then_shown_and_each_pays_their_own(tmp_path):
    table = eclipse(tmp_path, "human", "guest")
    token = table.join("Orion")
    assert table.lives == [LIVES[2]] * 2
    say(table, "Z")
    seen = table.snapshot()
    assert seen["letters"] == {} and seen["last"] == [] and "Z:" not in table.view(token)["text"]
    with pytest.raises(Refused):
        say(table, "A")
    table.act("T", 0, token, "Je tente")
    assert table.lives == [4, 5] and table.snapshot()["letters"] == {"Z": None, "T": 1} and "Je tente" in table.view(token)["text"]


def test_the_same_wrong_letter_costs_both_and_the_same_good_one_is_signed_once(tmp_path):
    table = eclipse(tmp_path, "human", "guest")
    token = table.join("Orion")
    for letter in "ZT":
        turn = len(table.turns)
        table.act(letter, turn)
        table.act(letter, turn, token)
    assert table.lives == [4, 4] and table.letters == {"Z": None, "T": 0}


def test_two_who_say_the_word_together_both_keep_their_lives_and_the_first_signs(tmp_path):
    table = eclipse(tmp_path, "human", "guest")
    token = table.join("Orion")
    table.act("fantôme", 0)
    table.act("fantome", 0, token)
    assert table.over() == "won" and table.lives == [5, 5] and {e["by"] for e in table.snapshot()["word"]} == {0}


def test_who_is_out_watches_and_the_other_can_finish(tmp_path):
    table = eclipse(tmp_path, "human", "guest")
    token = table.join("Orion")
    for wrong, right in zip("ZYXWV", "FANTO"):
        turn = len(table.turns)
        table.act(wrong, turn)
        table.act(right, turn, token)
    assert table.lives == [0, 5] and table.over() is None
    with pytest.raises(Refused):
        say(table, "M")
    table.act("fantôme", 5, token)
    assert table.over() == "won"
    assert [e["by"] for e in table.snapshot()["word"]] == [1] * 7


def test_nothing_shown_says_the_secret_before_the_end(tmp_path):
    table = eclipse(tmp_path, "human", "guest")
    token = table.join("Orion")
    for letter, other in ("FA", "NZ", "TO"):
        turn = len(table.turns)
        table.act(letter, turn)
        table.act(other, turn, token)
        text = json.dumps([table.snapshot(), table.view(token)], ensure_ascii=False)
        assert "fantôme" not in text and "FANTÔME" not in text
    view = table.view(token)["text"]
    assert "human-0 (lives: 5) looks for the same word" in view
    assert "F A N T Ô _ _" in view and "nowhere: Z" in view and "said: B C D E G" in view


# ---- the chat

def test_the_chat_votes_for_letters_only(tmp_path):
    table = eclipse(tmp_path, "chat")
    assert table.chat("a", "m") == "vote for M"
    assert table.chat("b", "fantôme").startswith("refused") and table.chat("b", "gg").startswith("refused")
    table.chat("b", "e")
    table.chat("c", "E")
    assert table.snapshot()["chat"]["votes"] == {"M": 1, "E": 2}
    until(table, lambda: table.turns)
    assert table.turns == [["E"]] and table.snapshot()["chat"]["votes"] == {}


def test_a_guest_never_reads_the_votes(tmp_path):
    table = eclipse(tmp_path, "guest", "chat")
    token = table.join("Orion")
    table.chat("a", "m")
    assert "vote" not in str(table.view(token))


# ---- those who play alone

def test_an_agent_is_asked_for_a_letter_and_never_reads_the_secret(tmp_path):
    prompts, answers = [], iter(['{"letter": "E", "say": "La plus courante"}', '{"letter": "e"}', '{"letter": "maison"}', '{"letter": "fantome"}'])

    def ask(prompt):
        prompts.append(prompt)
        return next(answers)
    table = eclipse(tmp_path, "haiku", ask=ask)
    until(table, table.over)
    assert len(prompts) == 4 and "already been said" in prompts[2] and "does not fit" in prompts[3] and "La plus courante" in prompts[1]
    assert "7 letters: _ _ _ _ _ _ _" in prompts[0] and "_ _ _ _ _ _ E" in prompts[1]
    assert not any("fant" in bare(prompt).lower() for prompt in prompts)


def test_the_clever_program_reasons_from_what_is_shown():
    assert think(WORDS.words, shown("fantôme", {"E": 0}), {"E": 0}, {}) in set("AIRSTOLNU")
    seen = dict.fromkeys("FANTOM", 0)
    assert bare(think(WORDS.words, shown("fantôme", seen), seen, {})) in ("E", "FANTOME")
    assert think(WORDS.words, list("QQQQQ_"), {"Q": 0, "E": None}, {}) == next(letter for letter in USUAL if letter != "E"), "no such word: the usual letters"


def test_the_clever_program_finds_nearly_every_word():
    lost = 0
    for secret in random.Random(4).sample([WORDS.words[s] for s in WORDS.secrets if len(bare(WORDS.words[s])) >= SHORTEST], 20):
        letters, tried, wrong = {}, {}, 0
        while None in shown(secret, letters):
            choice = think(WORDS.words, shown(secret, letters), letters, tried)
            if bare(choice) == bare(secret):
                break
            if len(choice) > 1:
                tried[bare(choice)] = choice
            else:
                assert choice not in letters
                letters[choice] = 0 if choice in bare(secret) else None
            wrong += len(choice) > 1 or letters[choice] is None
        lost += wrong >= LIVES[1]
    assert lost <= 1


@pytest.mark.parametrize("kinds", [("clever",), ("simple", "clever")])
def test_the_programs_end_a_game_by_themselves(tmp_path, kinds):
    table = eclipse(tmp_path, *kinds)
    until(table, table.over, 60)


def test_the_secrets_are_long_enough_and_do_not_come_back_soon(tmp_path):
    archive = Archive(tmp_path / "eclipse.json")
    table = Eclipse(archive, pause=0, rng=random.Random(1))
    assert len(table.secrets) > 250 and min(len(bare(w)) for w in table.secrets) == SHORTEST
    archive.games = [{"secret": w} for w in table.secrets[:150]]
    for _ in range(40):
        table.new([{"kind": "human"}])
        assert table.secret not in table.secrets[:150]


# ---- a word somebody chose

def test_a_chosen_word_is_looked_for_as_it_was_written(tmp_path):
    table = Eclipse(Archive(tmp_path / "eclipse.json"), pause=0)
    table.new([{"kind": "guest"}], "Sorcieres")
    token = table.join("Orion")
    assert table.secret == "sorcières" and "chose this word" in table.view(token)["text"] and "sorci" not in str(table.snapshot()) + str(table.view(token))
    table.act("sorcières", 0, token)
    assert table.over() == "won"
    table.rematch()
    assert table.secret != "sorcières" and not table.snapshot()["chosen"]


@pytest.mark.parametrize("secret", ["zzzz", "deux mots", "os"])
def test_a_bad_chosen_word_leaves_the_running_game_alone(tmp_path, secret):
    table = eclipse(tmp_path, "human")
    say(table, "F")
    with pytest.raises(IllegalMove):
        table.new([{"kind": "human"}], secret)
    assert word(table) == "F______" and table.game == 1


def test_the_clever_program_can_find_a_chosen_plural(tmp_path):
    table = Eclipse(Archive(tmp_path / "eclipse.json"), pause=0)
    table.new([{"kind": "clever"}], "lunettes")
    until(table, table.over, 30)
    assert table.over() == "won"
