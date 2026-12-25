import pytest

from app.seriousness import QUESTIONS, decide


@pytest.mark.parametrize("help,kind,bye,mode", [
    (0.03, 0.07, 0.19, "tease"),
    (0.94, 0.68, 0.57, "help"),
    (0.47, 0.90, 0.95, "help"),  # not sure is sure enough
    (0.14, 0.98, 0.28, "kind"),
    (0.15, 0.97, 0.95, "kind"),  # grief comes before goodbye
    (0.04, 0.07, 0.98, "bye"),
    (0.06, 0.62, 0.83, "tease"),  # "What?" and "I'm dead tired"
])
def test_most_serious_wins(help, kind, bye, mode):
    assert decide({"help": help, "kind": kind, "bye": bye}) == mode


def test_every_mode_has_a_question():
    assert set(QUESTIONS) == {"help", "kind", "bye"}
