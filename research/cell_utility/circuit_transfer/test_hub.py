from bisect import bisect_right
from fractions import Fraction as F
import json
import os
import unittest
import hub_fit as h
import hub_eval as e


class Hub(unittest.TestCase):
    def test_minimum_not_submodular(self):
        # Two independent equipment failures. Only both destinations survive all scenarios.
        gains = lambda S:min(int(bool(S-{z})) for z in (0,1))
        self.assertLess(gains({0})+gains({1}),gains(set())+gains({0,1}))

    def test_log(self):
        weights = json.loads((h.HERE/"hub_lock.json").read_bytes())
        report = json.loads((h.HERE/"hub_score.json").read_bytes())
        for k,t in report.items():
            self.assertEqual(set(t["kept"]),set(h.members(weights[k]["robust"][t["k"]])))
            for x in t["cases"].values():
                n,a,b,c,d,f = x["chosen"]
                self.assertEqual(n,200*b-c)
                self.assertEqual(sum(x["source_changes"]),n-x["all"][0])
                self.assertEqual([sum(x["exposure"]),sum(v>0 for v in x["exposure"]),max(x["exposure"])],[a,d,f])

    @unittest.skipUnless(os.getenv("MATRIX"),"published input matrix")
    def test_rebuild(self):
        root = os.environ["MATRIX"]
        self.assertEqual(json.loads(json.dumps(e.run(root),default=str)),
                         json.loads((h.HERE/"hub_score.json").read_bytes()))

    @unittest.skipUnless(os.getenv("MATRIX"),"published input matrix")
    def test_replay(self):
        _,panels = h.validate(os.environ["MATRIX"])
        for k,p,idx,t,held in h.transfers(panels):
            s,tables,scale = h.tables(p,idx)
            n,v = h.observations(p,idx)
            for m in h.REMOVALS:
                scores,_,_ = e.evaluate(t,held,m,tables[m])
                for mask in (0,3,10,31,250,h.ALL):
                    val,net = F(0),0
                    for ii,i in enumerate(h.active(m)):
                        f = int(n[i].sum())
                        each = []
                        for b in range(5):
                            z = {-1:F(0)}
                            for j in h.members(mask):
                                if j!=i and j in h.active(m):
                                    prior = F(int(sum(v[i,:,j])),f)
                                    z[j] = (int(v[i,b,j])+32*prior)/(int(n[i,b])+32)
                            a = max(z,key=z.get)
                            val += int(n[i,b])*z[a]
                            each.append(a)
                        self.assertEqual(each,tables[m][mask,ii].tolist())
                        for q in held:
                            passed,c = t.responses[i][q]
                            a = each[bisect_right(e.CUTS,c)]
                            if not passed and a>=0:
                                y,u = t.responses[a][q]
                                net += y*200-u
                    self.assertEqual(val,F(s[m][mask],scale))
                    self.assertEqual(net,int(scores[mask,0]))
