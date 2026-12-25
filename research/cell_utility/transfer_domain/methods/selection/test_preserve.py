import itertools
import json
import unittest

import numpy as np

from .preserve import HERE,guard,provider,root,choose


class Guard(unittest.TestCase):
    def test_exhaustive(self):
        vals = list(itertools.product((-1,0,1),repeat=3))
        a,b = map(np.array,zip(*itertools.product(vals,repeat=2)))
        prior = choose(a)
        for bits in itertools.product((False,True),repeat=3):
            mask = np.array(bits)
            pred = guard(a,b,mask)
            for i in range(3):
                if not mask[i]:
                    self.assertTrue(np.array_equal(prior==i,pred==i))
            self.assertTrue(np.all(pred[prior<0]==prior[prior<0]))
        with self.assertRaises(ValueError):
            guard(a,b*np.nan,mask)

    def test_providers(self):
        dev = [("A","M"),("B","M"),("A","N")]
        p = np.array([0,0,-2,2,0])
        prev = [None,("B","T"),("A","M"),("B","T"),("C","M")]
        self.assertEqual(provider(p,prev,dev,reject=False).tolist(),[0,1,-2,2,0])
        self.assertEqual(provider(p,prev,dev,reject=True).tolist(),[-2,-2,-2,2,-2])

    def test_results(self):
        src = json.loads((HERE/"results.json").read_bytes())
        r = json.loads((HERE/"preserve.json").read_bytes())
        self.assertEqual(r["reference"],root(src))
        self.assertTrue(r["passed"])
        self.assertEqual(r["unseen_correct_lost"],0)
        for k,stats in r["stats"].items():
            if k in src["stats"]:
                self.assertEqual(stats,src["stats"][k])
            diffs = r["comparisons"][k]
            a = "guard" if k in ("abstain","previous") else "transition_C"
            for field,n in diffs["calls"].items():
                self.assertEqual(sum(s[field] for s in diffs["methods"]),n)
                self.assertEqual(sum(diffs[s][field] for s in ("exact","renamed","novel")),n)
            self.assertEqual(stats["groups"]["calls"]["final"]-r["stats"][a]["groups"]["calls"]["final"],
                             diffs["calls"]["gated_gain"]-diffs["calls"]["gated_loss"])
