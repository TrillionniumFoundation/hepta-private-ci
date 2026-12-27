from collections import Counter
import copy
import json
from pathlib import Path
import unittest
import order_guard as g

R = json.loads(Path(__file__).with_name("order_guard.json").read_bytes())


class Guard(unittest.TestCase):
    def test_threshold(self):
        self.assertEqual(g.test(1,[(4,1),(5,1),(2**32-1,2**32-1),(3,0)]),[0,1,0,1])
        self.assertEqual(g.test(0,[(0,0),(1,0),(2,1),(3,1)]),[0,1,0,1])

    def test_visibility(self):
        record = [[0,3,1,1],[1,2,1,0]]
        data = [record,copy.deepcopy(record)]
        prior = Counter({((0,3),0):2,((1,2),0):3})
        self.assertEqual(g.decide(data,prior,"length",1,g.test),[1,1])
        data[1][0][3] = 0
        data[0][1][3] = 1
        self.assertEqual(g.decide(data,prior,"length",1,g.test),[1,1])
        prior[(0,3),0] += 1
        self.assertEqual(g.decide(data,prior,"length",1,g.test),[0,0])
        data[1][0][2] = 0
        self.assertEqual(g.decide(data,prior,"length",1,g.test),[0,1])

    def test_batches(self):
        a = [2,3,[[0,3,1,1]]]
        b = [2,3,[[0,3,1,0]]]
        raw = [(1,"mini",[b]),(0,"gpt",[a]),(0,"mini",[a])]
        z,x,_ = g.replay(raw,("domain","length",1),2,g.test)
        self.assertEqual(z["all"][2:7],[1,0,1,0,-2])
        raw[2] = (0,"mini",[[2,3,[[0,3,0,0]]]])
        z,x,_ = g.replay(raw,("domain","length",1),2,g.test)
        self.assertEqual(x[1][2],0)
        self.assertEqual(x[2][2],1)
        self.assertEqual(g.replay(raw[::-1],("domain","length",1),2,g.test)[0],z)

    def test_replay(self):
        self.assertEqual(g.report(),R)
        z = R["results"]["shared"][g.MAIN]
        self.assertEqual(z["summary"]["all"][:8],[756,5201,55,27,28,97,41,0])
        self.assertEqual(z["summary"]["unseen"][:7],[213,1518,0,0,0,0,0])
        self.assertEqual([v[6] for v in z["without"]],[53,36,41,42])
        self.assertTrue(R["passed"])
        self.assertFalse(R["live"])


if __name__=="__main__":
    unittest.main()
