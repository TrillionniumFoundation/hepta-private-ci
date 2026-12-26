import unittest

from . import sharecheck as s


class Project(unittest.TestCase):
    def test_distinct(self):
        self.assertEqual(s.project(1|2|16|128),1|16|64)
        # Different versions may need opposite signs on the same coordinate.
        self.assertFalse(s.p.exists([1,2],1)[0])
        self.assertTrue(s.p.exists([s.project(1),s.project(2)],1)[0])
