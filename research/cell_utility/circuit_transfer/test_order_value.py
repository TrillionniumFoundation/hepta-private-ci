from itertools import product
from fractions import Fraction as F
import unittest
import json
import os
from pathlib import Path
import order_value as q


RESULT = json.loads(Path(__file__).with_name("order_value.json").read_bytes())
EVENTS = json.loads(Path(__file__).with_name("order_value_events.json").read_bytes())
ARGS = [os.getenv(k) for k in ("ORDER_ARCHIVE","ORDER_TELE")]


def enumerate_tree(samples):
    nodes = {p[0] for row in samples for p in row}
    values = []
    for active in product((0,1),repeat=len(nodes)):
        enabled = dict(zip(sorted(nodes),active,strict=True))
        values.append(sum(next((q.utility(x) for x in row if enabled[x[0]]),0) for row in samples))
    return max(values)


class Value(unittest.TestCase):
    def test_tree(self):
        for u in product((0,1),repeat=5):
            a,b,c,d,e = u
            rows = [[[0,2,1,a],[1,1,1,d]],[[0,2,1,b],[1,1,1,e]],[[0,2,1,c],[2,1,1,1]],[[0,2,1,0]]]
            self.assertEqual(q.oracle(rows)[0],enumerate_tree(rows))
        with self.assertRaises(ValueError):
            q.oracle([[[0,2,1,1]],[[0,1,1,1]]])

    def test_gates(self):
        for p,flag in [(F(1,2),False),(F(3,5),True),(F(1,10),False)]:
            self.assertEqual(q.propose(lambda *args:(("x","y"),p,1),1,())[1],flag)
        self.assertEqual(q.best([0]*5),"watch")
        self.assertEqual(q.best([-1,5,5,3,0]),"raw1")
        end = [[0,0,0,0],[1,2,1,0],[2,3,1,0]]
        self.assertEqual(q.score(2,end,"gated2")[6:9],[-2,2,1])
        self.assertEqual(q.choose(end,"first"),1)

    def test_replay(self):
        for key,s in EVENTS.items():
            batches = {(t,n):v for t,n,v in s}
            self.assertEqual(q.evaluate(batches),RESULT["domains"][key])
            reverse = {(t,n):v[::-1] for t,n,v in s[::-1]}
            self.assertEqual(q.evaluate(reverse),RESULT["domains"][key])
        self.assertEqual(q.combine(RESULT["domains"].values()),RESULT["summary"])
        x = RESULT["summary"]["shared"]
        self.assertEqual(x["all"]["first"][:7],[756,5201,268,63,205,265,-145])
        self.assertEqual(x["unseen"]["first"][:7],[213,1518,66,1,65,1,-129])
        self.assertFalse(RESULT["passed"] or RESULT["live"])

    @unittest.skipUnless(all(ARGS),"original simulated trajectories")
    def test_archives(self):
        self.assertEqual(q.measure(*map(Path,ARGS)),(RESULT,EVENTS))


if __name__=="__main__":
    unittest.main()
