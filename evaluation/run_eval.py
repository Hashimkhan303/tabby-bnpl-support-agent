import json
import time
from collections import defaultdict
from pathlib import Path

from app.agent import answer_question

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

with open(ROOT / "data" / "knowledge_base.json", encoding="utf-8") as f:
    fact_ids = [item["id"] for item in json.load(f)]

with open(HERE / "questions.json", encoding="utf-8") as f:
    questions = json.load(f)

REFUSALS = ["don't have", "do not have", "no information", "not have information",
            "contact tabby support", "not able to"]
OFFTOPIC = ["only help", "can only", "only assist", "unrelated"]


def norm(text):
    text = (text or "").lower().replace("\u2019", "'")
    for dash in ("\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "-"):
        text = text.replace(dash, " ")
    return " ".join(text.split())

results = []
for q in questions:
    r = answer_question(q["question"], [])
    reply = norm(r["reply"])
    retrieved = [fact_ids[i] for i in r["sources"]]

    retrieval_hit = None
    if q["type"] == "kb":
        retrieval_hit = any(f in retrieved for f in q["expected_facts"])
        ok = (not r["escalated"]) and any(norm(k) in reply for k in q["any_of"])
    elif q["type"] == "escalate":
        ok = r["escalated"]
    elif q["type"] == "unknown":
        ok = r["escalated"] or any(p in reply for p in REFUSALS)
    else:
        ok = any(p in reply for p in OFFTOPIC)

    if r["response_type"] == "error":
        ok = False

    results.append({
        "id": q["id"], "type": q["type"], "question": q["question"],
        "passed": ok, "retrieval_hit": retrieval_hit,
        "retrieved": retrieved, "escalated": r["escalated"],
        "reply": r["reply"], "tokens": r["tokens_used"],
        "seconds": r["response_time"],
    })
    print(("PASS " if ok else "FAIL "), q["id"], q["question"])
    time.sleep(1.5)

by_type = defaultdict(list)
for x in results:
    by_type[x["type"]].append(x["passed"])

kb_items = [x for x in results if x["type"] == "kb"]
total = len(results)
passed = sum(x["passed"] for x in results)

print("\n===== SUMMARY =====")
print(f"Overall answer accuracy: {passed}/{total} = {passed / total:.0%}")
for t, vals in by_type.items():
    print(f"  {t}: {sum(vals)}/{len(vals)} = {sum(vals) / len(vals):.0%}")
hits = sum(1 for x in kb_items if x["retrieval_hit"])
print(f"Retrieval hit rate (kb questions): {hits}/{len(kb_items)} = {hits / len(kb_items):.0%}")

with open(HERE / "results.json", "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)

print("\nFailures:")
for x in results:
    if not x["passed"]:
        print("-", x["id"], x["question"])
        print("  reply:", x["reply"][:200].replace("\n", " "))