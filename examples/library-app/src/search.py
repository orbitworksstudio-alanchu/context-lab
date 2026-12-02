"""Simple title and author search over the catalogue."""

from typing import Iterable, List

from books import Book
from textutils import normalize_text


def search_books(books: Iterable[Book], query: str) -> List[Book]:
    needle = normalize_text(query)
    return [b for b in books if needle in normalize_text(b.title) or needle in normalize_text(b.author)]
