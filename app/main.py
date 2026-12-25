from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.books import BOOKS

PUBLIC = Path(__file__).resolve().parent.parent / "public"
SHOWN = ("id", "title", "author", "caller", "place", "before", "after")

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/api/books")
def books() -> list[dict]:
    return [{field: getattr(book, field) for field in SHOWN} for book in BOOKS.values()]


if PUBLIC.is_dir():  # Vercel serves these itself; this is for running locally
    app.mount("/", StaticFiles(directory=PUBLIC, html=True))
