"""
prepare_dataset.py - Step 1 of AskSearch: turn the raw Ask Ubuntu Posts.xml
into a clean, smaller JSON Lines file (one search document per line).

Why this step exists
--------------------
Posts.xml is ~1.4 GB, so we STREAM it (never load it whole). In the file every
post is one <row .../> element whose data lives in ATTRIBUTES:
  PostTypeId=1 -> question (has Title, Tags, ViewCount, AnswerCount)
  PostTypeId=2 -> answer   (has ParentId = the question it answers)
One search document = one question + its best answers, so the median
document is comfortably over the 100-word requirement.

Usage:
  python prepare_dataset.py Posts.xml docs.jsonl --keep-every 3
"""
import argparse, html, json, re, statistics
import xml.etree.ElementTree as ET

TAG_RE = re.compile(r"<[^>]+>")          # strips HTML tags from Body
TAGLIST_RE = re.compile(r"<([^>]+)>")    # "<boot><password>" -> ["boot","password"]
WS_RE = re.compile(r"\s+")


def clean_html(raw):
    """HTML body -> plain text. Strip tags first, then decode entities."""
    return WS_RE.sub(" ", html.unescape(TAG_RE.sub(" ", raw or ""))).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("posts_xml")
    ap.add_argument("out_jsonl")
    ap.add_argument("--keep-every", type=int, default=3,
                    help="keep every Nth qualifying question (spreads the "
                         "subset across all years instead of only 2010-2012)")
    ap.add_argument("--max-answers", type=int, default=3,
                    help="best answers (by score) merged into each document")
    ap.add_argument("--include-closed", action="store_true")
    args = ap.parse_args()

    docs = {}        # question Id -> document dict (only the ones we keep)
    answers = {}     # question Id -> list of (score, text)
    qualifying = 0

    context = ET.iterparse(args.posts_xml, events=("start", "end"))
    _, root = next(context)              # keep the root so we can free memory
    for event, row in context:
        if event != "end" or row.tag != "row":
            continue
        a = row.attrib
        ptype = a.get("PostTypeId")

        if ptype == "1":
            ok = int(a.get("AnswerCount", 0)) >= 1 and \
                 (args.include_closed or "ClosedDate" not in a)
            if ok:
                qualifying += 1
                if qualifying % args.keep_every == 0:
                    qid = int(a["Id"])
                    docs[qid] = {
                        "id": qid,
                        "title": clean_html(a.get("Title")),
                        "tags": TAGLIST_RE.findall(a.get("Tags", "")),
                        "question": clean_html(a.get("Body")),
                        "score": int(a.get("Score", 0)),
                        "views": int(a.get("ViewCount", 0)),
                        "answer_count": int(a.get("AnswerCount", 0)),
                        "accepted": "AcceptedAnswerId" in a,
                        "created": a["CreationDate"],
                    }
        elif ptype == "2":
            pid = int(a.get("ParentId", 0))
            if pid in docs:              # answers come after their question
                answers.setdefault(pid, []).append(
                    (int(a.get("Score", 0)), clean_html(a.get("Body"))))

        row.clear()                       # free this row's memory
        if len(root) > 5000:
            root.clear()

    word_counts = []
    with open(args.out_jsonl, "w", encoding="utf-8") as out:
        for qid, d in docs.items():
            best = sorted(answers.get(qid, []), reverse=True)[:args.max_answers]
            d["answers"] = [text for _, text in best]
            d["words"] = len((d["title"] + " " + d["question"] + " " +
                              " ".join(d["answers"])).split())
            word_counts.append(d["words"])
            out.write(json.dumps(d, ensure_ascii=False) + "\n")

    print(f"Documents written : {len(docs)}")
    if word_counts:
        print(f"Median words/doc  : {statistics.median(word_counts)}")
        print(f"Years covered     : {min(d['created'][:4] for d in docs.values())}"
              f" - {max(d['created'][:4] for d in docs.values())}")


if __name__ == "__main__":
    main()
