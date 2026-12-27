"""Growth tests separate exact identities from changes in the chosen prediction rule."""
import json
from math import comb
import unittest

import numpy as np

from massive_frontier import ROOT,body,evaluate
from massive_growth import (CELLS,DIAG,RUNS,SIZES,analyze,center,moments,partition,permute,problem)


class Growth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.args = problem()

    def test_orders(self):
        task = self.args[0]
        orders = set()
        for i in RUNS:
            a = permute(task,i)
            self.assertEqual(sorted(a.tolist()),list(range(712)))
            self.assertEqual(len({tuple(a[:n]) for n in SIZES}),len(SIZES))
            orders.add(tuple(a))
        self.assertEqual(len(orders),len(RUNS))

    def test_regularity(self):
        task,demo,x,p,_,_ = self.args
        rows,y = demo.admit(15,7)
        z = x[rows]
        a,b = moments(z,y)
        for m in CELLS:
            w = center(a,b,p,m)
            error = m*z.T@(z@w-np.eye(60)[y])+DIAG@(w-p)
            self.assertLess(np.max(abs(error)),1e-9)
        with self.assertRaises(ValueError):
            moments(z+.000001,y)

    def test_repartition(self):
        task,demo,x,p,_,_ = self.args
        reference = None
        for m in CELLS:
            n,c,_,models = partition(task,demo,x,p,6,m)
            self.assertGreater(n,0)
            self.assertLessEqual(n,m)
            if reference is None:
                reference = models["exact"]
                self.assertEqual(c,1)
            self.assertTrue(np.array_equal(reference,models["exact"]))

    def test_reports(self):
        r = analyze()
        self.assertEqual(body(r)+b"\n",(ROOT/"massive_growth.json").read_bytes())
        ref = r["growth"]["paths"][0][-1]
        self.assertEqual(ref[:3],[712,114,38])
        self.assertEqual(ref[3:],r["repeat"][0][1:])
        self.assertTrue(all(row[1][0]==0 for rows in r["cells"].values() for row in rows))

    def test_optimal(self):
        result = evaluate()
        self.assertEqual(body(result)+b"\n",(ROOT/"massive_frontier.json").read_bytes())
        self.assertEqual(result["counts"],{k:comb(12,k) for k in range(13)})
        graph = result["schedule"]["3"]
        dev = result["development"]
        # Independent dynamic program for the best total at each exact price.
        values = {0:0}
        for i,row in enumerate(dev):
            nxt = {}
            for mask,hit in row.items():
                self.assertTrue(mask&(1<<i))
                for count,val in values.items():
                    k = count+mask.bit_count()-1
                    nxt[k] = max(nxt.get(k,0),val+hit)
            values = nxt
        for edges,best in values.items():
            self.assertEqual(graph[str(edges)]["dev"],best)
        for price,chosen in result["choices"]["3"].items():
            self.assertEqual(chosen,max(values,key=lambda k:(values[k]-int(price)*k,-k)))
        for limit,options in result["schedule"].items():
            for k,row in options.items():
                self.assertLessEqual(max(v.bit_count()-1 for v in row["graph"]),int(limit))
                self.assertEqual(sum(v.bit_count()-1 for v in row["graph"]),int(k))


if __name__=="__main__":
    unittest.main()
