from fractions import Fraction as F
import json
from unittest import TestCase
from .run import HERE,BASIS,digest,lock
from .policy import PERIODS


class Records(TestCase):
    def setUp(self):
        self.data = json.loads((HERE/"results.json").read_bytes())

    def test_accounting(self):
        base = json.loads((BASIS/"results.json").read_bytes())
        self.assertEqual(self.data["source"],lock())
        self.assertEqual(self.data["baseline"],digest(base))
        for key,item in self.data["tables"].items():
            self.assertEqual(digest(item),key)
            rows = item["methods"]
            low = F(item["lower"][0])
            optimum = min((F(rows[str(d)]["maximum"]),d) for d in PERIODS)
            self.assertEqual(optimum[1],item["best_hindsight"])
            self.assertTrue(low<=optimum[0]<=F(rows[str(item["preset"])]["maximum"])<=F(item["upper"]))
            for k,rec in rows.items():
                for phase in ("up","down","iid","persistent"):
                    a,g,m,r,o = map(F,rec[phase][-5:])
                    self.assertTrue(0<=m<=F(item["eligible"],2))
                    self.assertEqual(g+r,o)
                    self.assertTrue(0<=r<=F(rec["maximum"]))
                if rec["recovery"]:
                    h,n,un = map(F,rec["recovery"][:3])
                    self.assertTrue(min(h,n,un)>=0 and h+n+un==1)
                    if h and k.isnumeric():
                        self.assertTrue(1<=F(rec["recovery"][-1])<=int(k))
                    if k=="1":
                        self.assertEqual(un,0)
            for policy,detail in item["detail"].items():
                summary = rows[policy]
                self.assertEqual(digest(detail),summary["all"])
                for direction,label in enumerate(("up","down")):
                    i = min(range(len(detail)),key=lambda j:(-F(detail[j][direction][3]),j))
                    self.assertEqual([i,*detail[i][direction]],summary[label])

    def test_frozen(self):
        for token in self.data["exchanged"]["matched"]["fresh"]["1"]:
            item = self.data["tables"][token]
            tape = item["detail"]["latch"]
            # No successful conditional singleton purchases remain possible
            # after the latch first observes a failure. Gate success and paid
            # failure have probability 1/4 at each independent candidate.
            positions = sum(F(row[2][1])!=F(nxt[2][1]) for row,nxt in zip(tape,tape[1:]))
            self.assertEqual(positions,item["eligible"])
            for up,down,r in tape:
                no = F(r[1])
                left = no.denominator.bit_length()-1
                self.assertEqual(no,F(1,1<<left))
                self.assertEqual(F(r[0]),F(3,4)**(positions-left)*(1-no))
