"""
autocomplete.py - word suggestions while the user types (a TRIE).

What is a trie?
    A tree where every step down is one letter.  The path from the root to a
    node spells a prefix:   root -> 'i' -> 'n' -> 's'   is the prefix "ins".
    Every word that starts with "ins" lives somewhere below that node.

Why it is fast
    Each node stores its own TOP-K most popular words (by document frequency),
    worked out once when the trie is built.  A suggestion is then just
    "walk down one node per letter, return the node's list": the cost depends
    on the length of the prefix, not on the 300,000 words in the lexicon.

Only useful words go in: they must appear in at least MIN_DOC_FREQ documents
(drops typos and random identifiers), contain a letter, and be short enough
to be a real word.  This also keeps memory small.
"""
import re

MIN_DOC_FREQ = 3
MAX_WORD_LEN = 25
TOP_K = 5                       # each node remembers this many suggestions
_HAS_LETTER = re.compile(r"[a-z]")


class _Node:
    # __slots__ stops Python giving every node a big dict -> much less memory
    __slots__ = ("children", "top")

    def __init__(self):
        self.children = None    # {letter: _Node}, created only when needed
        self.top = []           # best words below this node, most popular first


class Autocomplete:
    def __init__(self, lexicon, min_doc_freq=MIN_DOC_FREQ, top_k=TOP_K):
        """lexicon = {"word": [word_id, doc_freq, total_freq]}"""
        self.top_k = top_k
        self.root = _Node()
        self.num_words = 0

        # Most popular words first, so the first words to reach a node are
        # exactly its top-k and we never have to sort inside the trie.
        popular = sorted(
            (w for w, entry in lexicon.items()
             if entry[1] >= min_doc_freq and len(w) <= MAX_WORD_LEN and _HAS_LETTER.search(w)),
            key=lambda w: (-lexicon[w][1], w))
        for word in popular:
            self._insert(word)
            self.num_words += 1

    def _insert(self, word):
        node = self.root
        for letter in word:
            if node.children is None:
                node.children = {}
            child = node.children.get(letter)
            if child is None:
                child = node.children[letter] = _Node()
            node = child
            if len(node.top) < self.top_k:
                node.top.append(word)

    def suggest(self, prefix, k=5):
        """Up to k words starting with `prefix`, most popular first."""
        if not prefix:                  # nothing typed yet -> nothing to suggest
            return []
        node = self.root
        for letter in prefix.lower():
            if node.children is None or letter not in node.children:
                return []
            node = node.children[letter]
        return node.top[:k]
