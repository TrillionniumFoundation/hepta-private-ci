import unittest

import numpy as np

from .cold import delta, report, fresh
from .fit import WIDTH, digest
from .source import D, K


class Cold(unittest.TestCase):
    def test_deletion_and_ties(self):
        r = np.array([[0,1,2,0,1,0,0],[1,2,2,1,1,0,0]])
        a = np.array([[1,2,2,1,1,0,0],[1,2,2,1,1,0,0]])
        t = report(dict(increment=[a,r,r],frozen=[r,a,r],hybrid=[a,r,a],
                        periodic=[a,r,r],initial=[r,a,r]))
        self.assertEqual(t["change"]["increment"],dict(gained=1,lost=1,complete=0,
            api=0,step=0,extra_false=0,files=[1,-1,0],worst_without_one=-1))
        self.assertEqual(t["change"]["hybrid"]["files"],[0,0,1])
        self.assertEqual(t["change"]["frozen"]["complete"],0)
        with self.assertRaises(ValueError):
            delta(a,r*2)

    def test_epochs_and_cloning(self):
        rng = np.random.default_rng(8)
        p = (rng.normal(size=(D,WIDTH)),rng.normal(size=(WIDTH+1,K)))
        b = (rng.normal(size=(1060,D)),rng.integers(0,K,1060))
        h = digest(p)
        q = fresh(p,b,41,2)
        self.assertEqual(h,digest(p))
        self.assertEqual(digest(q),digest(fresh(p,b,41,2,epochs=8)))
        self.assertNotEqual(digest(q),digest(fresh(p,b,41,2,epochs=1)))
        with self.assertRaises(ValueError):
            fresh(p,b,41,2,epochs=0)
