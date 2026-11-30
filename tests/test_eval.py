import json

import make_sample_pdf
import run_eval


def test_question_set_matches_the_sample_pdf():
    """Every expected answer must really be on the page the question points to."""
    items = json.loads((run_eval.HERE / "questions.json").read_text(encoding="utf-8"))
    assert len(items) == 40
    for item in (i for i in items if i["answerable"]):
        title, lines = make_sample_pdf.PAGES[item["page"] - 1]
        page = " ".join([title, *lines]).lower()
        for group in item["keywords"]:
            if {"no ", "not "} & set(group) or "not eligible" in group:
                continue  # yes/no answers use the model's own wording
            assert any(w in page for w in group), item["question"]


def test_report():
    source = [{"page": 2, "score": 0.7}]
    good = run_eval.grade(
        {"question": "a", "answerable": True, "page": 2, "keywords": [["25"]]},
        {"answered": True, "answer": "25 [1]", "sources": source},
    )
    refused = run_eval.grade(
        {"question": "b", "answerable": False},
        {"answered": False, "answer": "I don't know", "sources": source},
    )
    assert good["passed"] and refused["passed"]
    assert "1/1" in run_eval.report([good, refused], 0)
