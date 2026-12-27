import unittest
from hashlib import sha256
from collections import Counter
from .replay import Source,instantiate,allocate


class Causal(unittest.TestCase):
    def test_later_feedback_cannot_move_locked_state(self):
        vault=Source()
        peers=instantiate()
        def lock(block,part="prior"):
            return allocate(vault,frozenset(block),part,peers,sha256(),Counter(),Counter())
        self.assertFalse(lock("a")[0])
        vault.release(frozenset("a"),[(i,(5,b"p"),2) for i in range(3) for _ in range(24)])
        ready,cold=lock("b")
        self.assertTrue(ready)
        vault.release(frozenset("b"),[(i,(5,b"p"),0) for i in range(3) for _ in range(24)])
        self.assertEqual(cold["H",7][5],(24,0))
        self.assertEqual(peers["R",7].table[b"p"],(24,0))
        self.assertTrue(lock("c")[0])
        self.assertEqual(peers["H",7].table[5],(12,12))
        self.assertFalse(lock("ab","disjoint")[0])
        self.assertFalse(peers["H",7].table)

    def test_same_family_forbidden(self):
        vault=Source()
        vault.release(frozenset("a"),[])
        with self.assertRaises(ValueError):
            vault.directory(frozenset("a"),"disjoint")
