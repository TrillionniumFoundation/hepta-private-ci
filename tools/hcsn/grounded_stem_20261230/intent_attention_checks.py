"""Synthetic-only checks. No corpus, model downloads, or classifier labels."""
import time
import unittest
from unittest.mock import patch

import numpy as np
if __package__:
    from . import intent_attention as att
else:
    import intent_attention as att


def exact(weight, ids):
    # Independent integer reference only. Never imported by the forward program.
    return weight[ids].sum(axis=0,dtype=np.int64)


def short_batch():
    rng = np.random.default_rng(731912)
    w = rng.integers(-12,13,(1017,150),dtype=np.int64)
    w[rng.random(w.shape)<.875] = 0
    w.flags.writeable = False
    rows = [rng.choice(len(w),size=int(n),replace=False).tolist()
            for n in rng.integers(0,19,5500)]
    start = time.perf_counter()
    actual = np.stack([att.scores(w,ids) for ids in rows])
    elapsed = time.perf_counter()-start
    expected = np.stack([exact(w,ids) for ids in rows])
    return dict(events=sum(map(len,rows)), sentences=len(rows), cells=expected.size,
                mismatches=int(np.count_nonzero(actual!=expected)),seconds=elapsed)


class Checks(unittest.TestCase):
    def test_empty_and_counts(self):
        for n in (0,1,1017):
            w = np.zeros((n,150),dtype=np.int64)
            s = att.scores(w,[])
            self.assertEqual(s.shape,(150,))
            self.assertEqual(s.dtype,np.int64)
            self.assertFalse(s.any())
            counts = att.parameters(w)
            self.assertEqual(counts,dict(knowledge=150*n,fixed=202650,total=150*n+202650,
                                         fixed_nonzero=1050,total_nonzero=1050))
        w[0,0] = 5
        self.assertEqual(att.parameters(w)["total_nonzero"],1051)
        s = att.scores(w,[0])
        s[0] = 0
        self.assertEqual(w[0,0],5)

    def test_subsets_and_permutations(self):
        rng = np.random.default_rng(479)
        w = rng.integers(-12,13,(150,9),dtype=np.int64).T
        for mask in range(1 << 9):
            ids = [i for i in range(9) if (mask >> i) & 1]
            y = exact(w,ids)
            for order in (ids,ids[::-1]):
                np.testing.assert_array_equal(att.scores(w,order),y,strict=True)

    def test_full_context_rounding(self):
        rng = np.random.default_rng(7218)
        w = rng.integers(-12,13,(1017,150),dtype=np.int64)
        w[:,0] = 12
        w[:,1] = -12
        w[:,2] = np.where(np.arange(1017)%2,12,-12)
        w[:,3] = 0
        self.assertLess(att.error_bound(len(w)), 3.e-9)
        for n in (1,2,3,7,31,64,127,255,256,511,512,1016,1017):
            ids = list(range(n))
            target = exact(w,ids)
            raw = att._forward(w,ids)[-1]*(n+1)
            self.assertLessEqual(float(np.abs(raw-target).max()),att.error_bound(n))
            np.testing.assert_array_equal(att.scores(w,ids),target,strict=True)
        self.assertEqual(target[:4].tolist(),[12204,-12204,-12,0])

    def test_causal_prefix(self):
        w = np.random.default_rng(577).integers(-12,13,(10,150),dtype=np.int64)
        ids = [0,4,1,2,5]
        out = att._forward(w,ids)
        altered = att._forward(w,[0,4,1,9,7])
        np.testing.assert_array_equal(out[:3],altered[:3])
        self.assertFalse(np.array_equal(out[-1],altered[-1]))
        for k,i in enumerate(ids):
            expected = w[i]+exact(w,ids[:k+1])/(k+1)
            np.testing.assert_allclose(out[k],expected,rtol=0,atol=1e-13)
        np.testing.assert_allclose(out[-1],exact(w,ids)/6,rtol=0,atol=1e-13)

    def test_layers_are_live(self):
        w = np.full((3,150),4,dtype=np.int64)
        ids = [0,1,2]
        baseline = att._forward(w,ids)
        with patch.object(att,"_V",np.zeros_like(att._V)):
            self.assertFalse(att._forward(w,ids)[-1].any())
        with patch.object(att,"_UP",np.zeros_like(att._UP)):
            np.testing.assert_array_equal(att._forward(w,ids),baseline*.5)
        self.assertTrue(np.all(att.scores(w,ids)==12))

    def test_thresholds_ties_and_cancellation(self):
        w = np.zeros((3,150),dtype=np.int64)
        w[0,:5] = [5,3,-12,-7,0]
        w[1,:5] = [-2,0,12,0,-1]
        w[2,:5] = [-3,-3,0,7,1]
        self.assertEqual(att.scores(w,[0])[:2].tolist(),[5,3])
        self.assertEqual(att.scores(w,[np.int64(0),1])[:2].tolist(),[3,3])
        self.assertFalse(att.scores(w,[0,1,2]).any())

    def test_reject_bad_inputs(self):
        w = np.zeros((3,150),dtype=np.int64)
        for bad in ([1,1],[-1],[3],[True],[1.0],(1,),[np.bool_(False)]):
            with self.assertRaises(ValueError):
                att.scores(w,bad)
        for bad in (w.astype(np.int32),w.astype(float),w[:,:149],w[:,0],
                    np.zeros((1018,150),dtype=np.int64),w+13,w-13):
            with self.assertRaises(ValueError):
                att.scores(bad,[])
        for value in (np.inf,np.nan,.1,13.,1.+1e-10):
            with self.assertRaises(ArithmeticError):
                att._quantize(np.full(150,value),1)

    def test_5500_synthetic_short_inputs(self):
        report = short_batch()
        self.assertEqual(report["cells"],825000)
        self.assertEqual(report["mismatches"],0)
        self.assertLess(report["events"],55000)
        if __name__ == "__main__":
            print(report)


if __name__ == "__main__":
    unittest.main(verbosity=2)
