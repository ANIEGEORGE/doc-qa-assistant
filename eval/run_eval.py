"""Runs the 40 questions against a running server and writes eval/results.md and .json.

Upload ONLY sample_docs/sample_scheme.pdf first. Standard library only:
    python eval/run_eval.py
"""
import argparse
import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent


def matches(answer: str, keyword_groups: list[list[str]]) -> bool:
    text = answer.lower() + " "
    return all(any(word in text for word in group) for group in keyword_groups)


def grade(item: dict, response: dict) -> dict:
    sources = response["sources"]
    row = {
        "question": item["question"],
        "answerable": item["answerable"],
        "answered": response["answered"],
        "top_score": sources[0]["score"] if sources else 0.0,
        "answer": response["answer"],
    }
    if item["answerable"]:
        row["page_found"] = any(s["page"] == item["page"] for s in sources)
        row["passed"] = response["answered"] and matches(
            response["answer"], item["keywords"]
        )
    else:
        row["passed"] = not response["answered"]
    return row


def ratio(rows: list[dict], key: str) -> str:
    return f"{sum(bool(r[key]) for r in rows)}/{len(rows)}" if rows else "n/a"


def report(rows: list[dict], errors: int) -> str:
    yes = [r for r in rows if r["answerable"]]
    no = [r for r in rows if not r["answerable"]]
    lines = [
        "# Evaluation results",
        "",
        "| Metric | Result |",
        "|---|---|",
        f"| Correct page in the retrieved sources | {ratio(yes, 'page_found')} |",
        f"| Answerable questions passing the keyword check | {ratio(yes, 'passed')} |",
        f"| Unanswerable questions correctly refused | {ratio(no, 'passed')} |",
        f"| Requests that errored (not scored) | {errors} |",
        "",
    ]
    if yes and no:
        low_yes = min(r["top_score"] for r in yes)
        high_no = max(r["top_score"] for r in no)
        lines += [
            f"Lowest top score of an answerable question: {low_yes}",
            f"Highest top score of an unanswerable question: {high_no}",
            "",
            "## Effect of the MIN_SCORE gate",
            "",
            "| MIN_SCORE | Answerable wrongly blocked | Unanswerable blocked before the model |",
            "|---|---|---|",
        ]
        for t in (0.45, 0.50, 0.55, 0.60, 0.65, 0.70):
            lines.append(
                f"| {t:.2f} | {sum(r['top_score'] < t for r in yes)}/{len(yes)} "
                f"| {sum(r['top_score'] < t for r in no)}/{len(no)} |"
            )
        lines.append("")
    lines += ["## Failed questions (read each one by hand)", ""]
    failed = [r for r in rows if not r["passed"]]
    lines += [
        f"- **{r['question']}** (score {r['top_score']}): {r['answer']}" for r in failed
    ] or ["None."]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--delay", type=float, default=6.0, help="seconds between calls")
    args = parser.parse_args()

    items = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    rows, errors = [], 0
    for number, item in enumerate(items, start=1):
        url = f"{args.url}/ask?" + urllib.parse.urlencode({"q": item["question"]})
        request = urllib.request.Request(
            url, headers={"X-API-Key": os.environ.get("APP_API_KEY", "")}
        )
        try:
            with urllib.request.urlopen(request, timeout=90) as res:
                row = grade(item, json.load(res))
            rows.append(row)
            print(f"{number:>2}. {'PASS' if row['passed'] else 'FAIL'}  {item['question']}")
        except Exception as exc:
            errors += 1
            print(f"{number:>2}. ERROR {item['question']} ({exc})")
        time.sleep(args.delay)

    (HERE / "results.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    text = report(rows, errors)
    (HERE / "results.md").write_text(text, encoding="utf-8")
    print("\n" + text)


if __name__ == "__main__":
    main()
