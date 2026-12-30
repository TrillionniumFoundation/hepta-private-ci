"""Checks use only artificial arrays and the speaker-free selector manifest."""
from pathlib import Path
import sys
import unittest
import numpy as np

if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parent))
import human_digit as a
import human_digit_channel as b
import human_digit_eval as run


class Contracts(unittest.TestCase):
    def test_manifest_groups(self):
        rows = run.manifest()
        seen = set()
        for split,count,size in (("cal",60,503324),("dev",20,115230),("test",100,631832)):
            chosen = [r for r in rows if r["split"]==split]
            self.assertEqual((len(chosen),sum(r["size"] for r in chosen)),(count,size))
            labels = {r["group"] for r in chosen}
            self.assertFalse(labels & seen)
            seen.update(labels)
            self.assertTrue(min(r["take"] for r in chosen)>=15)
        self.assertEqual(len(seen),6)

    def test_alignment(self):
        for m in (a,b):
            for n,p in ((1,1),(2,5),(7,1),(8,4),(2,13)):
                x = np.arange(n*p,dtype=float).reshape(n,p)%9/9
                d = np.full((n+1,p+1),np.inf)
                d[0,0] = 0
                for i in range(n):
                    for j in range(p):
                        w = x[i,j]
                        d[i+1,j+1] = min(d[i,j]+2*w,d[i,j+1]+w+m.GAP,d[i+1,j]+w+m.GAP)
                self.assertAlmostEqual(m._dtw(x[None])[0],d[-1,-1]/(n+p))

    def test_per_person_pool(self):
        # Two perfect copies within one speaker contribute only one vote.
        x = np.r_[np.zeros(20),np.full(20,6.),np.full(20,12.)]
        for m in (a,b):
            self.assertTrue(np.all(m._pool(x)==2))
            self.assertTrue(np.all(m._pool(x[::-1])==2))

    def test_zero_is_not_silence(self):
        for m in (a,b):
            self.assertIsNone(m._features(bytes(8192),m.WARP))
            self.assertEqual(m._result([0.0]+[1.0]*17)["digit"],0)
            self.assertIsNone(m._result([0.1]*18)["digit"])
            self.assertIsNone(m._result([0.1]*10+[0.01]*8)["digit"])

    def test_bad_tokens(self):
        for m in (a,b):
            with self.assertRaises(ValueError):
                m._features(b"x",m.WARP)
            with self.assertRaises(ValueError):
                m.Reader([])
        with self.assertRaises(ValueError):
            run.score(b"{}", "no", "dev")

    def test_finite_synthetic_features(self):
        pcm = (15000*np.sin(np.arange(3500)/13)).astype("<i2").tobytes()
        for m in (a,b):
            feature = m._features(pcm,m.WARP)
            self.assertTrue(np.isfinite(feature).all())
            self.assertEqual(feature.shape[0],len(m.WARP))


if __name__=="__main__":
    unittest.main()
