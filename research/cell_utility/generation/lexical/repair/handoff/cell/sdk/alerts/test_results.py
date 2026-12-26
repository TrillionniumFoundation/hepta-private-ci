"""Validate only aggregate releases. No public archive or external action."""
import unittest

from .verify import release


class Release(unittest.TestCase):
    def test_all(self):
        self.assertEqual(release(), 18*(17+4*7+4+6))
