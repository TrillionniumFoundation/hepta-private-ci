import json
import os
from pathlib import Path
import unittest

import numpy as np

import dispatch_audit as a
from dispatch_audit import w,f,Q,check,HERE


class Worker(unittest.TestCase):
    def test_branches(self):
        for q in w.GRID:
            for d in (1,16,21,257):
                for n in (1,11,d,d+1,4095):
                    self.assertEqual(w.decide(q,n,d),16*n<=q*d)
        self.assertEqual(w.online([[0]*len(w.GRID) for _ in range(6)],0),16)

    def test_equivalent(self):
        g = np.random.default_rng(9321)
        for n,d,k in ((8,115,16),(35,35,11),(78,21,14)):
            x = g.integers(0,2,size=(n,d)).astype(float)
            x[:,-1] = x[:,0]
            x[-1] = x[0]
            y = np.eye(k)[g.integers(0,k,n)]
            p,u = w.solve(x,y,False),w.solve(x,y,True)
            np.testing.assert_array_equal(u,p)
            self.assertLess(w.validate(x,y,[],p)[0],2**36)
            p[0,0] += 2**18
            with self.assertRaises(ValueError):
                w.validate(x,y,[],p)

    def test_graph(self):
        v = a.locked()
        costs = []
        for r in v["records"]:
            self.assertEqual(f.profiles(r["teacher"]),r["metrics"])
            costs.append(r["teacher"]["receipt"]["cost"])
        self.assertEqual(sum(r["metrics"]["correct"] for r in v["records"]),113)
        self.assertEqual(f.select(costs),v["graph"])
        self.assertEqual(v["graph"]["peers"],[1,0,3,2])
        self.assertEqual([x[:3] for x in v["graph"]["paths"]],
                         [[16,16,16],[16,14,16],[15,15,16],[15,16,16]])

    def test_report(self):
        r = a.run(HERE)
        self.assertEqual(r,json.loads((HERE/"dispatch_score.json").read_bytes()))
        self.assertFalse(r["production"] or r["passed"] or r["payment"])
        self.assertEqual(sum(s["coefficients"] for s in r["devices"]),1742429)
        for s in r["devices"]:
            self.assertFalse(s["passed"])
            for row in s["rows"]:
                if not row["difference"]:
                    self.assertEqual(Q(row["matched"]),0)
                if row["label"] in ("primal","dual"):
                    self.assertGreater(Q(row["saving"][0]),0)
                else:
                    self.assertLessEqual(Q(row["matched"]),0)

    def test_negative(self):
        p = a.locked()
        for field in ("action","cpu","length","threshold","proof"):
            x = a.read(HERE,0)
            z = x["receipt"]
            case = z["log"][3]
            if field=="action":
                case[1][4][2][0] ^= 1
            elif field=="cpu":
                case[1][4][2][1] = 0
            elif field=="length":
                case[1].pop()
            elif field=="threshold":
                z["thresholds"][1] = 0
            else:
                case[2][0] = 2**36+1
            with self.assertRaises(ValueError):
                a.inspect(0,x,p)

    @unittest.skipUnless(os.getenv("JOBS"),"public input arrays")
    def test_full(self):
        root = Path(os.environ["JOBS"])
        for i,t in enumerate(a.locked()["records"]):
            self.assertEqual(f.checked(t["teacher"],root,i,"learn"),t["seal"])
        self.assertEqual(a.run(HERE,root),a.run(HERE))


if __name__=="__main__":
    unittest.main()
