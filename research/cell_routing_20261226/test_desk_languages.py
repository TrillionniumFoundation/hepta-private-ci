"""Check all deterministic phrase circuits and changes to witness and model boundaries."""
from itertools import permutations,product
import json
from pathlib import Path
import unittest

import numpy as np

from desk_engine import engine
from desk_fit_semantic import decode,space
from desk_language_evidence import closed,replay,verify
from desk_languages import EXPECTED,OBS,episodes,stamp
from desk_multi_sdk import expand,load,partition
from desk_panel import digest

BASE = Path(__file__).resolve().parent


class Languages(unittest.TestCase):
    def test_counts(self):
        seqs = [(*p,4) for k in (3,4) for p in permutations(range(4),k)]
        for r in product(range(5),repeat=5):
            correct = calls = 0
            for path in seqs:
                for expected in path:
                    calls+=int(r[expected]!=4)
                    if r[expected]!=expected:
                        break
                else:
                    correct+=1
            self.assertEqual(closed(r),(8*correct,8*calls))

    def test_controller(self):
        names,tables = load(BASE)
        self.assertEqual(len(names),531)
        groups = partition(tables)
        self.assertEqual(sorted(j for t in groups for j in t),list(range(531)))
        self.assertEqual(len(groups),395)
        for prefix in "0123":
            s = prefix+"23401"*24
            self.assertEqual(decode(s),expand(s))
        for bad in ("2","0"*120,"1"+"2"*119+"5","4"+"3"*120):
            with self.assertRaises(ValueError):
                expand(bad)

    def test_space(self):
        rng = np.random.default_rng(4608)
        a = rng.normal(size=(120,6))
        k = a@a[:30].T
        x,meta = space(k)
        self.assertEqual(meta[0],6)
        np.testing.assert_allclose(x@x[:30].T-1,k,rtol=1e-12,atol=1e-12)
        k[30,2]+=1
        with self.assertRaises(ValueError):
            space(k)

    def test_replay(self):
        path = next(episodes())
        test = engine(OBS,EXPECTED)[-2]
        for prefix in range(len(path)+1):
            for action in range(5):
                row = list(EXPECTED)
                if prefix<len(path):
                    row[path[prefix]] = action
                seen,moves,events,ok,total = replay(path,row)
                self.assertEqual(seen,path[:len(moves)])
                self.assertEqual((events,ok,total),test(path,moves))
        with self.assertRaises(ValueError):
            engine(OBS+[OBS[0]],EXPECTED+[1])

    def test_witness(self):
        names,tables = load(BASE)
        record = {"inputs":digest([names,tables]),"catalog":stamp(),"sizes":[1,2,3]}
        data = dict(record,elapsed=23)
        verify(record,data)
        for k,v in (("elapsed",True),("inputs",""),("sizes",[2,3,1]),("extra",1)):
            with self.assertRaises(ValueError):
                verify(record,dict(data,**{k:v}))


if __name__=="__main__":
    unittest.main()
