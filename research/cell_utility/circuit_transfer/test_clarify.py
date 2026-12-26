from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import unittest
import clarify as q

HERE = Path(__file__).resolve().parent
COST = F(1,10)


class Ask(unittest.TestCase):
    def test_hidden(self):
        for a,b in zip(q.law()[::2],q.law()[1::2]):
            if a.kind not in ("either","hidden","correction"):
                continue
            self.assertNotEqual(a.wanted,b.wanted)
            for n in range(5):
                self.assertEqual(q.key(a,False,n),q.key(b,False,n))
                self.assertEqual(q.key(a,True,n)==q.key(b,True,n),a.kind!="correction")

    def test_budget(self):
        for b in (1,2,3):
            reachable = sum(w.wanted<(1<<b) for w in q.law())
            for flag in (True,False):
                g = q.Game(flag,b,20)
                best = g.solve(COST)[0]
                self.assertLessEqual(best.hit,reachable*q.D)
                if b>1:
                    self.assertEqual(best.hit,reachable*q.D)
                else:
                    self.assertEqual(best.ask,0)

    def test_prices(self):
        for flag,budget,reliability in product((True,False),(1,2,3),(10,15,18,20)):
            g = q.Game(flag,budget,reliability)
            rows = g.frontier()
            for t in (F(),F(1,71),F(4,113),COST,F(9,20),F(1)):
                exact = g.solve(t)[0]
                self.assertEqual(exact.net(t),max(v.net(t) for v in rows))
            if reliability==10:
                self.assertEqual(len(rows),1)
                self.assertEqual(rows[0].ask,0)

    def test_replay(self):
        self.assertEqual(q.run(),json.loads((HERE/"clarify.json").read_bytes()))
        g = q.Game(True,3,20)
        _,policy,_ = g.solve(COST)
        for op in (-2,1):
            invalid = dict(policy)
            invalid[q.key(q.law()[0],True,0)] = op
            with self.assertRaises(ValueError):
                g.forward(invalid)

    @unittest.skipUnless(os.getenv("PEER49"),"upstream integral not set")
    def test_peer_panel(self):
        raw = (Path(os.environ["PEER49"])/"neuro_joint/student_teacher_liftfresh/integral.json").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(),"d35320411375b84431373e3c74e37403e385ef26cfd53f3e99b0b9b8ee08b6fc")
        data = json.loads(raw)
        for tag,part in data["integral"].items():
            for mode in ("prefix","scope"):
                ref = part["measures"][mode]
                got = q.Game(mode=="scope",int(tag),20).solve(F(),False)[0]
                self.assertEqual(got.hit,q.D*ref["exact"])
                self.assertEqual(got.read,q.D*(ref["details"]+ref["profiles"]))
                self.assertEqual(got.net(0)/(q.N*q.D),F(ref["net"]))
