"""
ranking.py - how TechSeek decides which result comes first.

A document's score is built from three kinds of evidence, as the course asks:

  1. FREQUENCY  - how often the query word appears in the document body
                  (log-scaled, so 50 mentions are not 50x better than 1),
                  and how rare the word is overall (idf).
  2. POSITION   - where the word appears: in the title, in the tags, or
                  early in the body. A title hit is worth far more than a
                  body hit, and a body hit near the start is worth more
                  than one near the end.
  3. METADATA   - the community's own judgement: votes (score), number of
                  answers, and views. Equal text matches are separated by
                  the better-rated question.

All the weights are constants at the top of this file, so they can be
explained in the report and tuned in one place.
"""
import math

# ---- field weights (POSITION evidence) ---------------------------------
W_TITLE = 5.0        # word is in the title
W_TAG = 3.0          # word is one of the tags
W_BODY = 1.0         # word is in the question/answers (times log frequency)
W_FIRST_POS = 1.0    # bonus for appearing early in the body
POSITION_SCALE = 50  # a first position of 50 words halves the early bonus

# ---- other weights -------------------------------------------------------
W_META = 1.0         # how much the metadata bonus counts against the text score
SEMANTIC_WEIGHT = 0.5  # a similar word counts half as much as the exact word


def idf(n_docs, doc_freq):
    """Rare words are more informative than common ones."""
    return math.log(1.0 + n_docs / max(doc_freq, 1))


def term_score(title_tf, tag_tf, body_tf, first_pos):
    """Score of ONE word in ONE document, before multiplying by idf.

    Arguments are exactly the numbers stored in an inverted-index posting:
    [doc_id, title_tf, tag_tf, body_tf, first_body_pos].
    """
    score = 0.0
    if title_tf:
        score += W_TITLE
    if tag_tf:
        score += W_TAG
    if body_tf:
        score += W_BODY * (1.0 + math.log(body_tf))                 # frequency
        if first_pos is not None and first_pos >= 0:                  # position
            score += W_FIRST_POS / (1.0 + first_pos / POSITION_SCALE)
    return score


def meta_bonus(meta):
    """Extra points from votes, answer count and views (all log-scaled)."""
    votes = max(meta.get("score") or 0, 0)
    answers = meta.get("answer_count") or 0
    views = meta.get("views") or 0
    bonus = math.log1p(votes) + 0.5 * math.log1p(answers) + 0.1 * math.log1p(views / 100.0)
    return W_META * bonus
