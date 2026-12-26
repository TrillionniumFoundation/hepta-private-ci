import unittest
from unittest.mock import patch
import numpy as np

from loop_compile import design, graphs, pack, tokens, plain, shape
from loop_active import request


class Loop(unittest.TestCase):
    def test_malformed(self):
        base = list(enumerate([0,1,2,0,1,2]))
        for ms in (base[:5], base+[base[0]], [base[0]]+base[:5], base[:5]+[(5,4)],
                   base[:5]+[(5,True)], base[:5]+[(-1,2)]):
            with self.assertRaisesRegex(ValueError,"distinct"):
                pack(ms,4)
        with self.assertRaises(ValueError):
            tokens([0,0,-1,1,1,1],4,"field")

    def test_raw(self):
        for g in graphs().values():
            self.assertEqual(plain(g,[1]*6),6)
            for kind in ("field","message"):
                _,weights = design(g,kind)
                self.assertTrue(all(np.isin(x,[-1.,0.,1.,8.]).all() for x in weights.values()))

    def test_bad_graph(self):
        for bad in ([[6],[0,0,0]], [[6],[1,2,0],[0,1,0]], [[6],[2,0,0],[2,1,1]]):
            with self.assertRaises(ValueError):
                shape(dict(root=len(bad)-1,cut=None,nodes=bad))

    def test_unobserved(self):
        inputs = []
        def choose(obs):
            inputs.append(obs)
            return (4,2,6)[len(inputs)-1]
        with patch("loop_active.observe",side_effect=[210,80]):
            best, history = request(choose,None,None,200)
        self.assertEqual(best,80)
        self.assertEqual(history,[(4,3),(2,2)])
        self.assertEqual(inputs,[(0,0,0,0,0,0),(0,0,0,0,3,0),(0,0,2,0,3,0)])
        with self.assertRaisesRegex(ValueError,"invalid stop"):
            request(lambda x:6,None,None,200)
        with patch("loop_active.observe",return_value=10):
            with self.assertRaisesRegex(ValueError,"repeated"):
                request(lambda x:0,None,None,200)
