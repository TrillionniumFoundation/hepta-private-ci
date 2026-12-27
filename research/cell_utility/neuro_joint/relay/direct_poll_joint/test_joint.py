from itertools import product,combinations
from fractions import Fraction as F
import unittest
from .coupling import trim,at,sweep,combined,first_positive


def example(reward,target=(1,),messages=(0,1)):
    tapes = [[(("poll",0,2),[(0,0,0,0)],bytes([i])),
              (("assign",0,i),[(0,2,1,0),(i*reward,2,1,1)],None)] for i in range(2)]
    return sweep(messages,target,tapes,F(0))


class Test(unittest.TestCase):
    def test_trim(self):
        samples = list(product((-3,0,5),repeat=2))
        for basis in combinations(samples,4):
            table = trim(basis)
            for p in (F(j,20) for j in range(21)):
                self.assertEqual(at(table,p),at(basis,p))

    def test_merge(self):
        a = [(0,5),(8,-3),(3,4)]
        b = [(9,-6),(0,5),(5,4)]
        c = combined((a,b))
        for p in (F(j,20) for j in range(21)):
            self.assertEqual(at(c,p),at(a,p)+at(b,p))

    def test_interior(self):
        # Paying 15 for a 50% chance of 20 is dominated. Either extreme reveals the bit.
        row = example(20)
        self.assertEqual(row["vertex_min"],F(5,2))
        self.assertEqual(row["all"]["vertices"],[(0,0),(F(1,2),0),(1,F(5,2))])
        self.assertIsNone(row["all"]["fees"]["live1"]["threshold"])

    def test_strict(self):
        # At 50% coupling a revealed action worth 30 pays 7.5 extra per active decision.
        row = example(30)
        self.assertEqual(row["shared"]["fees"]["live1"]["threshold"],F(2,3))
        self.assertEqual(first_positive([(2,5)],F(2)),0)
        self.assertIsNone(first_positive([(2,5)],F(5)))
        self.assertEqual(first_positive([(2,5)],F(1)),"already")

    def test_silence(self):
        self.assertEqual(example(20,(0,))["vertex_max"],0)
        self.assertEqual(example(20,messages=(0,0))["vertex_max"],0)
