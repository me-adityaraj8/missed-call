import re

from app.books import BOOKS, LANGUAGES


def test_books_and_languages():
    assert list(BOOKS) == ["dracula", "poos-ki-raat"]
    assert " ".join(LANGUAGES) == "en-IN hi-IN bn-IN ta-IN te-IN gu-IN kn-IN ml-IN mr-IN pa-IN od-IN"


def test_dracula_bookmark():
    b = BOOKS["dracula"]
    assert b.before.endswith("The castle is a veritable prison, and I am a prisoner!")
    assert b.after.startswith("When I found that I was a prisoner")
    assert b.after.endswith("not to awake his suspicion.")
    assert "Gutenberg" not in b.before + b.after
    assert "CHAPTER" not in b.before + b.after


def test_poos_ki_raat_bookmark():
    b = BOOKS["poos-ki-raat"]
    assert b.after.startswith("जब किसी तरह न रहा गया")
    assert "अलाव" in b.after and "नीलगाय" not in b.after
    assert not re.search("[A-Za-z]", b.before + b.after)
