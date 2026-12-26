from unittest import TestCase
from fractions import Fraction as Q

from . import evaluate as e

i,m,np = e.i,e.m,e.np


class Posterior(TestCase):
    def test_inputs(self):
        rng = np.random.default_rng(371)
        counts = i.profiles(rng.integers(0,5,size=(m.P,m.B)))
        answers = rng.integers(0,i.b.l.SHORT*i.g.a.VALUES,size=(16,96),dtype=np.uint32)
        tables = i.b.Curves(None,[np.arange(i.b.q.c.LIMIT)%16]*7,[np.arange(16)]*7,
                            [np.roll(answers,j,axis=0) for j in range(7)])
        lookup = np.ones((m.P,96),dtype=i.k.F)
        peers = rng.integers(0,48,size=m.P)
        prices,local,combined,_ = i.compute(counts,tables,peers,lookup)
        self.assertTrue((local==combined).all())
        lookup = rng.random((m.P,96)).astype(i.k.F)
        previous = i.compute(counts,tables,peers,lookup)
        counts[1:] = [(0,0,0,0,32)]*(m.P-1)
        peers[1:] = 7
        updated = i.compute(counts,tables,peers,lookup)
        self.assertTrue((prices[0]==updated[0][0]).all())
        self.assertEqual(previous[1][0],updated[1][0])
        self.assertEqual(previous[2][0],updated[2][0])
        peers[10] = 48
        self.assertRaises(ArithmeticError,i.compute,counts,tables,peers,lookup)

    def test_cost(self):
        times = dict(bit_selection=dict(cpu=200),local_selection=dict(cpu=50),
                     tree=dict(children=200,cpu=20,wall=600))
        result = e.cost(1,times,e.f.tree.traffic(1),Q(1,4))
        self.assertEqual(Q(result["increment_cpu_seconds"]),Q(370,48*10**9))
        self.assertEqual(Q(result["byte_break_even"]),Q(6,47))
