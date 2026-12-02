"""Book catalogue."""

from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class Book:
    isbn: str
    title: str
    author: str


class Catalogue:
    def __init__(self) -> None:
        self._books: Dict[str, Book] = {}

    def add_book(self, book: Book) -> None:
        if book.isbn in self._books:
            raise ValueError(f"duplicate isbn {book.isbn}")
        self._books[book.isbn] = book

    def get_book(self, isbn: str) -> Book:
        return self._books[isbn]
