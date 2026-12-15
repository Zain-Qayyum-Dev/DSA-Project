"""Tests for semantic.py and build_embeddings.py, using tiny hand-made vectors."""
import gzip

import numpy as np
import helpers  # noqa: F401
import build_embeddings
from semantic import SemanticExpander

# 2-D toy vectors: delete/remove/erase point the same way, folder/directory another way
GLOVE_LINES = """5 2
delete 1.0 0.0
remove 0.95 0.31
erase 0.9 0.44
folder 0.0 1.0
directory 0.1 0.99
cat 0.7 -0.7
"""
LEXICON = {w: [i, 10, 10] for i, w in enumerate(
    ["delete", "remove", "erase", "folder", "directory", "unrelated"])}
LEXICON["cat"] = [9, 1, 1]       # only one document -> must be ignored


def make(tmp_path, glove_name="glove.txt.gz"):
    glove = tmp_path / glove_name
    with gzip.open(glove, "wt") as f:
        f.write(GLOVE_LINES)
    out = tmp_path / "vectors.npz"
    build_embeddings.build_embeddings(glove, LEXICON, out)
    return SemanticExpander(LEXICON, vectors_path=out), out


def test_build_keeps_only_lexicon_words_and_unit_vectors(tmp_path):
    _, out = make(tmp_path)
    data = np.load(out)
    assert sorted(data["words"]) == ["delete", "directory", "erase", "folder", "remove"]
    assert np.allclose(np.linalg.norm(data["vectors"], axis=1), 1.0)


def test_similar_words_are_found_best_first(tmp_path):
    sx, _ = make(tmp_path)
    result = sx.expand("delete", k=3)
    assert [w for w, _ in result] == ["remove", "erase"]
    assert result[0][1] > result[1][1] > 0.7


def test_word_itself_is_never_returned(tmp_path):
    sx, _ = make(tmp_path)
    assert "delete" not in [w for w, _ in sx.expand("delete", k=10)]


def test_k_limits_the_number_of_results(tmp_path):
    sx, _ = make(tmp_path)
    assert len(sx.expand("delete", k=1)) == 1


def test_unknown_and_rare_words_give_empty_list(tmp_path):
    sx, _ = make(tmp_path)
    assert sx.expand("zzzz") == []
    assert sx.expand("cat") == []
    assert sx.expand("unrelated") == []          # in lexicon but no vector


def test_unrelated_words_are_below_threshold(tmp_path):
    sx, _ = make(tmp_path)
    assert "folder" not in [w for w, _ in sx.expand("delete", k=10)]


def test_missing_vectors_file_has_a_helpful_error(tmp_path):
    try:
        SemanticExpander(LEXICON, vectors_path=tmp_path / "nope.npz")
    except FileNotFoundError as err:
        assert "build_embeddings" in str(err)
    else:
        raise AssertionError("expected FileNotFoundError")
