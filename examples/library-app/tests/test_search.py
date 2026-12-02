import unittest

from books import Book
from search import search_books


class SearchTests(unittest.TestCase):
    def test_accent_insensitive_title_search(self):
        books = [Book("1", "Café Stories", "A. Writer")]
        self.assertEqual(len(search_books(books, "cafe")), 1)
