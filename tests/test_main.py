from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_books_endpoint_hides_working_notes():
    books = client.get("/api/books").json()
    assert [b["id"] for b in books] == ["dracula", "poos-ki-raat"]
    assert books[0]["caller"] == "Jonathan Harker"
    assert set(books[0]) == {"id", "title", "author", "caller", "place", "before", "after"}


def test_page_is_served_locally():
    page = client.get("/")
    assert page.status_code == 200 and "Missed Call" in page.text


def test_private_files_are_not_served():
    for path in ("/.env", "/app/books.py", "/content/lines.json"):
        assert client.get(path).status_code == 404
