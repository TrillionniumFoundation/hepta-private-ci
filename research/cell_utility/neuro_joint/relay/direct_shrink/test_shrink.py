from unittest import TestCase

import numpy as np

from ..direct_history.system import COLUMNS
from ..direct_lexical.run import evaluate
from ..direct_stream.test_stream import synthetic
from .metric import MODES,SIGNS,estimate
from .run import simulate
from .schedule import credits,plans


class Rotation(TestCase):
    def test_metric(self):
        rng = np.random.default_rng(893536)
        x = rng.normal(0.,.05,(9,256))
        x[:,200:] = 0.
        g = rng.normal(0.,.3,256)
        matrices = {}
        for mode in MODES:
            v,matrix = estimate(x,49,g,mode)
            m = np.diag(matrix) if matrix.ndim==1 else matrix
            matrices[mode] = m
            self.assertLess(np.max(abs(m@v+4*v-g)),1.e-8)
            self.assertGreaterEqual(np.linalg.eigvalsh(m).min(),-1.e-10)
        self.assertTrue(np.allclose(matrices["half"],(matrices["full"]+matrices["diagonal"])/2))
        for mode in ("half","full"):
            self.assertTrue(np.array_equal(matrices[mode]*SIGNS[:,None]*SIGNS[None,:],
                                           matrices["flip"+mode]))
            self.assertTrue(np.allclose(np.linalg.eigvalsh(matrices[mode]),
                                        np.linalg.eigvalsh(matrices["flip"+mode])))

    def test_rotation(self):
        waves = synthetic()
        key = "retail_o4_forward"
        outcomes,clock = simulate(waves,key,"natural")
        baseline,_ = evaluate(waves,key,[credits(b)[0] for b in waves],
                              COLUMNS["first16"],4,4,"root")
        self.assertEqual([v[:7] for v in outcomes[0]["ledger"]],baseline["ledger"])
        self.assertEqual(outcomes[0]["methods"]["diagonal"]["later"],baseline["later"])
        self.assertEqual(len(clock["roots"]),8)

    def test_shadow(self):
        blocks = synthetic()[0]
        rows = [(np.c_[np.ones(len(x)),x],y.astype(float),None) for x,y,_ in blocks]
        budgets = [8]+[100000]*7
        for regime in ("common","natural"):
            results = plans(rows,budgets,1,[[0]*8 for _ in range(8)],[0]*8,[0]*8,regime)
            self.assertEqual([v.ledger[5] for v in results],
                             [0]*8 if regime=="common" else [0]+[1]*7)
