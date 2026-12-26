import itertools
import json
from pathlib import Path
import random
import unittest
from hashlib import sha256
import numpy as np

from .conflicts import graph,history,recheck
from .exact import certificate,check


class Tests(unittest.TestCase):
    def test_all_small_graphs(self):
        n = 5
        pairs = list(itertools.combinations(range(n),2))
        for x in range(1<<len(pairs)):
            edges = [0]*n
            for k,(i,j) in enumerate(pairs):
                if x>>k&1:
                    edges[i] |= 1<<j
                    edges[j] |= 1<<i
            all_nodes = (1<<n)-1
            optimum = max(mask.bit_count() for mask in range(1<<n)
                          if all(not mask&edges[i] for i in range(n) if mask>>i&1))
            keep,proof = certificate(all_nodes,edges)
            check(all_nodes,edges,keep,proof)
            self.assertEqual(len(keep),optimum)

    def test_enumerate_actions(self):
        gen = random.Random(3881)
        for _ in range(50):
            keys = [gen.randrange(4) for _ in range(24)]
            labels = [gen.randrange(3) for _ in keys]
            trials = [i//3 for i in range(24)]
            inputs = keys,trials,labels
            def evaluate(a):
                failed = [g for k,g,l in zip(*inputs) if a[k]!=l]
                return 24-len(failed),8-len(set(failed))
            pairs = list(map(evaluate,itertools.product(range(3),repeat=4)))
            for constraint in (False,True):
                mask,e,r = graph(*inputs,plurality=constraint)
                keep,proof = certificate(mask,e)
                check(mask,e,keep,proof)
                target = max(pairs)[1] if constraint else max(v for k,v in pairs)
                self.assertEqual(r["expected"],max(pairs)[0])
                self.assertEqual(len(keep),target)
                self.assertEqual(recheck(*inputs,keep,constraint)[1],target)

    def test_bad_proof(self):
        for p in [[[[0,1],[]]],[[[],["rectangle",[0],[1],0,0]]],
                  [[[],["crown",[0],[],0]]]]:
            with self.assertRaises(ValueError):
                check(3,[2,1],[1],p)

    def test_reset(self):
        x = np.array([[1],[1],[1],[1]])
        g = np.array([1,1,2,2])
        self.assertEqual(history(x,g,3).tolist(),[0,1,0,1])
        with self.assertRaises(ValueError):
            history(x,np.array([1,1,2,1]),2)

    def test_published(self):
        base = Path(__file__).resolve().parent
        x = json.loads((base/"alias.json").read_bytes())
        for f,d in x["pins"].items():
            self.assertEqual(sha256((base/f).read_bytes()).hexdigest(),d)
        self.assertEqual(len(x["cases"]),36)
        for d,n,m,ceil,cap in (("airline",4421,431,283,263),("retail",16611,1324,595,463)):
            for depth in (1,2,3):
                subset = [v for v in x["cases"] if v["domain"]==d and v["depth"]==depth]
                self.assertEqual([v["fold"] for v in subset],list(range(6)))
                for k in ("plurality","unrestricted"):
                    rows = [v[k] for v in subset]
                    for field,target in (("rows",n),("trials",m),("self_inconsistent",rows[-1]["self_inconsistent"])):
                        self.assertEqual(sum(r[field] for r in rows[:-1]),target)
                        self.assertEqual(rows[-1][field],target)
                    if depth==2:
                        self.assertEqual(rows[-1]["full"],cap if k=="plurality" else ceil)
