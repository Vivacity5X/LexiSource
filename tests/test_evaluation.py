"""Evaluation data exposed by the local dashboard."""

from app.evaluation import evaluation_report


def test_dashboard_report_contains_citation_and_refusal_rates():
    report = evaluation_report()
    metrics = report["metrics"]

    assert metrics["citation_accuracy_at_1"] == 18 / 32
    assert metrics["citation_accuracy_at_3"] == 30 / 32
    assert metrics["unsupported_refusal_rate"] == 7 / 8
    assert metrics["supported_false_refusal_rate"] == 5 / 32
    assert len(report["questions"]) == 40
    assert all(item["question"] for item in report["questions"])
