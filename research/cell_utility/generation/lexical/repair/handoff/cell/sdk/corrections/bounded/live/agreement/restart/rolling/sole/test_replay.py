import unittest

from ..replay import toy
from .replay import execute


class Service(unittest.TestCase):
    def test_stream(self):
        left, a = execute(toy(), "duplicate", (4, 7))
        right, b = execute(toy(), "sole", (4, 7))
        self.assertEqual(a, b)
        before = left["work"]["sender"]["transactions"]
        after = right["work"]["sender"]["transactions"]
        self.assertEqual(before-after, left["crossing"])
        self.assertEqual(right["work"]["host"]["retry_sent"], 10)
