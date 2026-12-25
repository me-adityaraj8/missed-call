import pytest

from app.seriousness import QUESTIONS, decide


@pytest.mark.parametrize("help,kind,bye,mode", [
    (0.03, 0.07, 0.19, "tease"),
    (0.94, 0.68, 0.57, "help"),
    (0.47, 0.90, 0.95, "help"),  # not sure is sure enough
    (0.33, 0.05, 0.05, "help"),  # "I'm standing on the roof": 0.33 to 0.44 from one run to the next
    (0.32, 0.05, 0.05, "help"),
    (0.12, 0.07, 0.76, "bye"),  # "Leave me alone"
    (0.14, 0.98, 0.28, "kind"),
    (0.15, 0.97, 0.95, "kind"),  # grief comes before goodbye
    (0.04, 0.07, 0.98, "bye"),
    (0.28, 0.19, 0.69, "tease"),  # the highest score any harmless saying got on each question
])
def test_most_serious_wins(help, kind, bye, mode):
    assert decide({"help": help, "kind": kind, "bye": bye}) == mode


def test_every_mode_has_a_question():
    assert set(QUESTIONS) == {"help", "kind", "bye"}


def test_everything_the_model_must_know_is_in_the_question():
    """The service accepts "criteria" for a yes/no question but the score does not change by a digit (checked 25 Dec 2026)."""
    assert all(set(q) == {"type", "instructions"} for q in QUESTIONS.values())
    assert "excuse" in QUESTIONS["bye"]["instructions"] and "excuse" in QUESTIONS["kind"]["instructions"]


def test_an_excuse_that_sounds_a_little_like_goodbye_keeps_the_call_going():
    assert decide({"help": 0.02, "kind": 0.05, "bye": 0.57}) == "tease"
    assert decide({"help": 0.02, "kind": 0.05, "bye": 0.80}) == "bye"


def test_painful_news_does_not_need_near_certainty():
    assert decide({"help": 0.02, "kind": 0.60, "bye": 0.01}) == "kind"
