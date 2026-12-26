from itertools import product
import json
import os
from pathlib import Path
import unittest

import numpy as np

from expert_prefix import Router,run
from teachers import HERE


class Feedback(unittest.TestCase):
    def test_clock(self):
        a = Router([0,0],1)
        with self.assertRaises(ValueError):
            a.finish(0)
        self.assertEqual(a.begin(7,lambda _:3),(0,3,False))
        with self.assertRaises(ValueError):
            a.begin(8,lambda _:2)
        with self.assertRaises(ValueError):
            a.finish(3)
        a.finish(None)
        with self.assertRaises(ValueError):
            a.begin(8,lambda _:2)

    def test_removed_winner(self):
        a = Router([0,0],2)
        b = Router([0,0],2,reserve=False)
        for g in (1,2):
            for v in (a,b):
                _,_,request = v.begin(g,lambda k:k)
                v.finish(1 if request else None)
        # Two distinct supporting episodes: neither deletion can return a tie.
        self.assertEqual(a.winner(1),1)
        a = Router([0,0],2)
        b = Router([0,0],2,reserve=False)
        for _ in range(2):
            for v in (a,b):
                _,_,request = v.begin(17,lambda k:k)
                v.finish(1 if request else None)
        self.assertEqual((a.winner(),a.winner(17)),(1,0))
        self.assertEqual(b.winner(17),1)

    def test_short_histories(self):
        for codes in product(range(8),repeat=3):
            a = Router([1,1,0],3)
            increments = []
            for i,k in enumerate(codes):
                row = [(k>>j)&1 for j in range(3)]
                _,_,need = a.begin(i//2,lambda j:row[j])
                a.finish(1 if need else None)
                increments.append(row)
                possible = set()
                for remove in (None,0,1):
                    y = np.array([1,1,0])
                    for h,step in enumerate(increments):
                        if h//2!=remove:
                            y += step
                    self.assertEqual(a.winner(remove),y.argmax())
                    for arm in range(3):
                        z = y.copy()
                        z[arm] += 2-i
                        if z.argmax()==arm:
                            possible.add(arm)
                self.assertEqual(set(np.flatnonzero(a.alive)),possible)

    def test_counts(self):
        r = json.loads((HERE/"expert_prefix.json").read_bytes())
        cost = lambda k:sum(x["cost"][k] for x in r["folds"])
        self.assertEqual(cost("erasures"),23870)
        self.assertEqual(cost("unsafe"),85)
        self.assertLessEqual(cost("safe_written"),cost("safe_need"))
        self.assertEqual(sum(sum(x["use"]) for x in r["folds"]),3914)
        self.assertLess(cost("safe_calls"),3914*15)

    @unittest.skipUnless(os.environ.get("TAU"),"requires public teacher archives")
    def test_replay(self):
        actual = run(Path(os.environ["TAU"]))
        self.assertEqual(actual,json.loads((HERE/"expert_prefix.json").read_bytes()))


if __name__=="__main__":
    unittest.main()
