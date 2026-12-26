from unittest import TestCase

import numpy as np

from ..direct_shards.wire import N
from ..direct_stream.test_stream import synthetic
from ..transport.frames import HEADER
from .edit import compare,dual,permutations,replicate


class Edit(TestCase):
    def test_primal(self):
        rng = np.random.default_rng(2652)
        for n in (1,27,512):
            a = np.zeros((n,N))
            a[:,:30] = rng.normal(0.,1.,(n,30))
            a[:,12] = a[:,7]
            y = rng.integers(0,2,n).astype(float)
            first = rng.normal(0.,.2,N)
            second = rng.normal(0.,.2,N)
            p,check,_ = compare(a,y,first,n%2)
            q = dual(a,y,second)
            self.assertLessEqual(np.linalg.norm(p-q),np.linalg.norm(first-second)+1.e-10)
            self.assertTrue(np.array_equal(p[30:],first[30:]))
            self.assertLessEqual(check["change"],1.e-10)
            with self.assertRaises(ValueError):
                compare(a,y,first[:-1],False)

    def test_permutations(self):
        waves = synthetic()
        for blocks in waves:
            left = permutations(blocks,"airline_gpt_forward")
            right = permutations(blocks,"airline_gpt_reverse")
            for (_,y,_),a,b in zip(blocks,left,right,strict=True):
                self.assertTrue(np.array_equal(a,b))
                self.assertTrue(np.array_equal(np.sort(a),np.sort(y)))

    def test_centers(self):
        rng = np.random.default_rng(537723)
        values = rng.normal(0.,1.,(8,N))
        centers,cost = replicate(values)
        self.assertTrue(np.array_equal(np.stack(centers),values))
        self.assertEqual(cost,7*(HEADER.size+8*N))

    def test_synthetic(self):
        from ..direct_stream.reference import replay
        from .run import evaluate
        waves = synthetic()
        frozen,reference = replay(waves)
        record,clock = evaluate("airline_gpt_forward",waves,frozen,reference)
        self.assertEqual(record["all"]["tasks"],32)
        self.assertEqual(record["later"]["tasks"],24)
        self.assertEqual([v["no_prior_step"] for v in record["waves"]],[True,True,False,False])
        for j,values in enumerate(record["waves"]):
            self.assertEqual(values["scores"]["central"],frozen["waves"][j]["scores"]["central"])
            self.assertEqual(values["traffic"]["shadows"],8*values["traffic"]["original"])
            self.assertEqual(len(clock[j]["edit_clocks"]),6)
