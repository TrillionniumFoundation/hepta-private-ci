from unittest import TestCase
from . import verify as v
from . import contrast as c


class Proof(TestCase):
    def test_adjacent(self):
        self.assertEqual(v.path(3,0,31),(0,0,False))
        self.assertEqual(v.path(3,0,32),(3,0,True))
        self.assertEqual(v.path(3,0,33),(3,3,False))
        self.assertEqual(v.path(0,3,32),(0,3,False))

    def test_bounds(self):
        atoms=[0,1,2]
        weights=[[0,1,1],[0,0,1],[1,1,0],[1,0,0]]
        original=c.case_values(weights,atoms,2,0)
        record=v.bounds(original,atoms,(2,0),weights)
        self.assertEqual(record["scenarios"],520)
        self.assertEqual(v.Q(record["groups"]["1"]["maximum"]),4)
        copy=v.stress(atoms,(2,0),weights)
        self.assertGreater(v.Q(copy["hidden"]["independent"]),v.Q(copy["hidden"]["copied"]))

    def test_unpack(self):
        body=c.encode([1,0]+[0]*2139,v.Q(7,8),v.Q(1,8),(0,1))
        self.assertEqual(v.unpack(body)[0][:3],[65535,0,0])
