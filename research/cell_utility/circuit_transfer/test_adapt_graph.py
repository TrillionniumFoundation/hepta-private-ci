from fractions import Fraction as Q
import json
import os
from pathlib import Path
import random
import unittest

import adapt_graph as g
import adapt_replay as run
import adapt_native as native


class Online(unittest.TestCase):
    def setUp(self):
        self.v = json.loads((run.HERE/"adapt_graph.json").read_bytes())

    def test_projection(self):
        randomizer = random.Random(84262)
        count = set()
        for L in (g.FAST,g.SLOW):
            scores = [[g.MAX]*m+[0]*(9-m) for m in range(1,10)]
            scores += [[randomizer.randrange(d+1) for _ in g.J]
                       for d in (128,L,L*2,g.MAX) for _ in range(50)]
            for v in scores:
                n,num = g.project(v,L)
                p = g.rational(v,L)
                self.assertEqual(tuple(Q(x,L*n) for x in num),p)
                self.assertEqual(sum(p),1)
                self.assertEqual(sum(x>0 for x in p),n)
                count.add(n)
                if max(v)+1<=g.MAX:
                    self.assertEqual(g.project([x+1 for x in v],L),(n,num))
                for t in (0,L,2520*L-1):
                    j = g.sample(n,num,L,t)
                    self.assertTrue(sum(p[:j])<=Q(t,2520*L)<sum(p[:j+1]))
        self.assertEqual(count,set(range(1,10)))

    def test_messages(self):
        m = [[0,1,g.SCALE],[g.SCALE,0,0],[1,1,1],[67,82,0]]
        wire = g.post(m)
        self.assertEqual(len(wire),14)
        self.assertEqual(g.unpack(wire),[[n-r[0] for n in r] for r in m])
        for bad in (wire[:-1],wire+b"!",b"\xff"*14):
            self.assertRaises(ValueError,g.unpack,bad)
        self.assertRaises(ValueError,g.post,[[0,0,4097]]*4)
        self.assertRaises(ValueError,g.observe,[wire]*3)

    def test_schedule(self):
        trial = [[1<<((1|2)+1)]]*4
        router = g.Router(g.FAST,4)
        wire,_ = g.feedback(trial)
        self.assertRaises(ValueError,router.commit,0,wire)
        for i in range(4):
            self.assertEqual(router.forecast(),((Q(1,9),)*9,)*4)
            self.assertRaises(ValueError,router.forecast)
            self.assertRaises(ValueError,router.commit,i+1,wire)
            self.assertRaises(ValueError,router.commit,i,wire[:-1])
            router.commit(i,wire)
        self.assertGreater(max(router.forecast()[0]),Q(1,9))

    def test_before_observation(self):
        ep = [[0]*3 for _ in g.V]
        t0 = run.task(ep)
        t1 = run.task([[4*(2**15-1)]*3 for _ in g.V])
        c1 = run.replay([t0],g.FAST,1,False,Q(),Q())
        c2 = run.replay([t1],g.FAST,1,False,Q(1),Q())
        self.assertEqual(c1["forecast"],c2["forecast"])
        self.assertEqual((Q(c1["mean"]),Q(c2["mean"])),(0,1))

    def test_record(self):
        values = list(self.v["panels"].values())
        self.assertEqual(len(values),24)
        self.assertEqual([sum(t[x] for t in values) for x in ("tasks","events","bytes")],
                         [912,49163,51072])
        self.assertEqual(run.summary(self.v["panels"]),self.v["groups"])
        self.assertEqual(sum(v["passed"] for v in self.v["groups"]),1)
        for v in values:
            for name in ("fast","slow","reverse"):
                item = v["models"][name]
                self.assertLessEqual(Q(item["regret"]),Q(item["limit"]))
                self.assertEqual(Q(item["regret"]),Q(v["oracle"])-Q(item["mean"]))
        self.assertFalse(self.v["production"] or self.v["passed"])

    @unittest.skipUnless(os.getenv("SWAP"),"requires locked hit masks")
    def test_recompute(self):
        frames = []
        self.assertEqual(run.run(Path(os.environ["SWAP"]),frames),self.v)
        self.assertEqual(len(frames),14592)

    def test_native_record(self):
        v = json.loads((run.HERE/"adapt_native.json").read_bytes())
        self.assertEqual([v[k] for k in ("frames","distinct","boundary_calls","logical_edges")],
                         [14592,4057,57154,222648])
        self.assertEqual(v["control"],dict(boundaries=172,range=18,shape=5))
        self.assertEqual(native.sha256((run.HERE/"adapt_graph.hia").read_bytes()).hexdigest(),
                         v["build"]["source"])

    @unittest.skipUnless(all(os.getenv(k) for k in ("SWAP","HIA","CC_HIA")),"native build")
    def test_native(self):
        record = json.loads((run.HERE/"adapt_native.json").read_bytes())
        del record["clocks"]
        self.assertEqual(native.verify(*(Path(os.environ[k]) for k in ("HIA","CC_HIA","SWAP"))),
                         record)


if __name__=="__main__":
    unittest.main()
