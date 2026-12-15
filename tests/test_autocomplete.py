"""Tests for autocomplete.py (trie)."""
import helpers  # noqa: F401
from autocomplete import Autocomplete

LEXICON = {   # word: [word_id, doc_freq, total_freq]
    "install": [0, 100, 300], "installed": [1, 40, 60], "installation": [2, 20, 25],
    "instance": [3, 8, 9], "insert": [4, 5, 5], "inside": [5, 60, 70],
    "java": [6, 50, 90], "javascript": [7, 10, 12],
    "rare": [8, 1, 1],           # appears in 1 document -> too rare
    "12345": [9, 90, 90],        # no letter -> not a word
    "a" * 30: [10, 50, 50],      # too long -> junk
}


def make():
    return Autocomplete(LEXICON)


def test_most_popular_words_come_first():
    assert make().suggest("ins") == ["install", "inside", "installed", "installation", "instance"]


def test_at_most_k_suggestions():
    assert len(make().suggest("ins", k=2)) == 2
    assert make().suggest("ins", k=2) == ["install", "inside"]


def test_prefix_that_is_a_whole_word():
    assert make().suggest("java") == ["java", "javascript"]


def test_unknown_prefix_gives_empty_list():
    assert make().suggest("zzz") == []
    assert make().suggest("installx") == []


def test_empty_prefix_gives_no_suggestions():
    assert make().suggest("") == []


def test_prefix_is_case_insensitive():
    assert make().suggest("INS") == make().suggest("ins")


def test_rare_numeric_and_overlong_words_are_left_out():
    ac = make()
    assert ac.suggest("rar") == []
    assert ac.suggest("123") == []
    assert ac.suggest("aaaa") == []
    assert ac.num_words == 8
