import unittest

from . import policy as p
from ..student_teacher_crosscell.generator import Record


class TestEvidence(unittest.TestCase):
    def test_balanced(self):
        items=(Record("1","drill","amber",True),
               Record("2","lathe","amber",False),
               Record("3","lathe","cobalt",False))
        key=p.profile("withdraw all drill",items)
        self.assertTrue(p.follow(key[:2]))
        self.assertEqual(p.proof(key),0)
        self.assertEqual(p.proof(key,True),p.UNKNOWN)
        # If the fourth were a completed drill, both hypotheses could have produced this.
        self.assertEqual(p.proof(p.profile("surrender all drill",items)),1)

    def test_positions(self):
        pair=((1,0),(1,1))
        self.assertFalse(p.follow(pair))
        self.assertEqual(p.proof(pair),p.UNKNOWN)
        self.assertEqual(p.proof(((1,1),(1,1)),True),1)
        self.assertEqual(p.proof(((0,0),(0,0))),0)

    def test_conflict(self):
        self.assertEqual(p.merge([p.encode(0),p.encode(1)]),p.UNKNOWN)
        self.assertEqual(p.merge([p.encode(0),p.encode(p.UNKNOWN)]),0)
        with self.assertRaises(ValueError):
            p.merge([bytes([3])])
