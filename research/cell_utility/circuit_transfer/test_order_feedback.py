import json
import os
from pathlib import Path
import unittest
from dataclasses import replace
import order_feedback as f


def row(t,g,y):
    return f.u.Record(t,g,0,0,frozenset(),tuple(y),(0,)*len(y))


R = json.loads(Path(__file__).with_name("order_feedback.json").read_bytes())
ARGS = [os.environ.get(k) for k in ("ORDER_ARCHIVE","ORDER_TELE")]


class Forward(unittest.TestCase):
    def setUp(self):
        self.train = [row(0,"train","ab")]
        self.test = [row(0,"a","cd"),row(0,"b","cd"),row(1,"a","cd"),row(2,"k","ef")]

    def test_temporal(self):
        p = f.replay(self.train,self.test)
        self.assertEqual(p,f.replay(self.train,list(reversed(self.test))))
        self.assertEqual(p["0"]["new"]["cue/all"][1],0)
        self.assertEqual(p["1"]["repeat"]["cue/all"][1],1)
        self.assertEqual(p["1"]["repeat"]["identity"][1],1)
        change = self.test[:2]+[replace(v,target=("x","y")) for v in self.test[2:]]
        self.assertEqual(p["0"],f.replay(self.train,change)["0"])
        self.assertEqual({k:p[k] for k in ("0","1")},f.replay(self.train,self.test[:3]))

    def test_subtract(self):
        prior = f.fit(self.test)
        same = [r for r in self.test if r.group=="a"]
        self.assertEqual(f.minus(prior,f.fit(same)),f.fit([r for r in self.test if r.group!="a"]))
        with self.assertRaises((ValueError,AssertionError,RuntimeError)):
            f.minus(f.fit(same),prior)

    def test_aggregates(self):
        self.assertEqual(f.combine(list(R["folds"].values())),R["summary"])
        self.assertEqual(len(R["folds"]),20)
        self.assertFalse(R["live"])
        v = R["summary"]
        self.assertEqual(v["new"]["path/all"],[289,11,12,260,785,2049,1561,289,7,0])
        self.assertEqual(v["repeat"]["path/all"][1],85)
        self.assertEqual(v["total"]["path/other"][1],64)
        self.assertEqual(v["total"]["identity"][1],156)

    @unittest.skipUnless(all(ARGS),"public simulations")
    def test_replay(self):
        self.assertEqual(f.report(*map(Path,ARGS)),R)


if __name__=="__main__":
    unittest.main()
