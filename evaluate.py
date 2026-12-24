"""Score the offline assistant on questions it was not built from."""
import json
import sys

from assistant.answer import Assistant
from assistant.database import DB, ROOT, build


def score(rows, bot):
    right, safe, wrong_answers, notes = 0, 0, 0, []
    for question, key, country, month in rows:
        found, reason = bot.understand(question)
        details = bot.details(question)
        answered = found is not None
        if key is None:
            safe += not answered
            ok = not answered
        else:
            ok = answered and (found, details["country"], details["month"]) == (key, country, month)
            right += ok
        wrong_answers += answered and not ok
        if not ok:
            notes.append({"question": question, "expected": key, "got": found or reason})
    known = sum(r[1] is not None for r in rows)
    return {"answerable": known, "answered_correctly": right, "out_of_scope": len(rows) - known,
            "out_of_scope_declined": safe, "wrong_answers_given": wrong_answers, "mistakes": notes}


if __name__ == "__main__":
    if not DB.exists():
        build()
    questions = json.loads((ROOT / "evaluation" / "questions.json").read_text())
    bot = Assistant()
    if "--tune" in sys.argv:
        print(json.dumps(score(questions["tune"], bot), indent=1))
    else:
        result = score(questions["test"], bot)
        (ROOT / "results").mkdir(exist_ok=True)
        (ROOT / "results" / "scores.json").write_text(json.dumps(result, indent=1))
        print(json.dumps(result, indent=1))
