from fractions import Fraction as F
import unittest

from main17 import dominates,frontier,quality


class Edited(unittest.TestCase):
    def test_exact(self):
        item = dict(mean="1/3",cvar="1/3",calls="5/4",J="19/80")
        self.assertEqual(quality(item),F(19,80))
        with self.assertRaises(ValueError):
            quality(dict(item,J="19/81"))

    def test_weak_order(self):
        origin = (0,0,0)
        d = dict(old=origin,tie=origin,saves=(-1,-1,-1),waste=(-1,0,1))
        self.assertFalse(dominates(origin,origin))
        self.assertTrue(dominates(origin,d["waste"]))
        self.assertEqual(frontier(d),["old","saves","tie"])
