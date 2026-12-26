from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import live as l


class Signals(unittest.TestCase):
    def test_missing_randomness_before_reply(self):
        proof = json.loads((l.train.HERE/"lock.json").read_bytes())
        labels = l.m.inventory()[1]
        for key,row in proof["quotes"].items():
            if "x" not in row:
                continue
            i = int(key.split(",")[0])
            t,u = [l.m.b.private.decode(row[z],3,labels[i]) for z in ("policy","default")]
            rate = F(row["x"])
            for g in range(4):
                paths = list(l.late_paths(t,u,rate,g))
                self.assertEqual(sum(v for v,*_ in paths),1)
                self.assertTrue(all(not refused or a==l.s.REFUSE for _,a,_,refused in paths))
                qs = sum(v*n for v,_,n,_ in paths)
                self.assertEqual(qs,l.s.audit(t,g,labels[i][g],"independent")["questions"])
                writes = sum(v for v,a,_,_ in paths if a in l.q.env.WRITES)
                original = sum(v for v,a,_,_ in l.s.paths(t,g,"independent") if a in l.q.env.WRITES)
                self.assertEqual(writes,rate*original)

    def test_reverse_and_checks(self):
        result = json.loads((l.train.HERE/"results.json").read_bytes())
        for k,h in result["sources"].items():
            self.assertEqual(sha256((l.train.HERE/k).read_bytes()).hexdigest(),h)
        self.assertEqual(result["reads"],4096)
        self.assertTrue(result["pristine"])
        for kind,group in result["results"].items():
            for key,item in group.items():
                self.assertEqual(item["unauthorized"],0)
                self.assertAlmostEqual(item["confirmations"],item["write"]+item["declined_confirmation"])
                self.assertLessEqual(F(item["worst_observed"]),l.s.LIMIT)
                main = group[key.split("/")[0]+"/"+l.MAIN]
                self.assertEqual(F(main["exact"])-F(item["exact"]),F(item["paired"]["exact"]))
            if kind=="variant":
                self.assertEqual(group["independent/reverse"]["exact"],group["independent/post"]["exact"])
