import json
import unittest
import numpy as np
from .screen import HERE,frontier,scores,split


class Screen(unittest.TestCase):
    def test_cut_never_breaks_ties(self):
        y = np.array([[1,1],[1,1],[0,0],[0,0]])
        # Choosing the first two would incorrectly pass if a tie were split.
        p = np.array([4.,3.,3.,1.])
        self.assertIsNone(frontier(p,y,3,2,.85)[0])
        self.assertEqual(frontier(p,y,3,1,.85)[0],4.)
        self.assertEqual(frontier(p,y,3,1,.5),(1.,dict(proposals=4,max_recall=2/3)))
        self.assertIsNone(frontier(p[:0],y[:0],1)[0])

    def test_prefix_can_recover(self):
        y = np.array([[0,0],[1,0],[1,1],[1,1],[1,1]])
        s = np.arange(5.,0,-1)
        self.assertEqual(frontier(s,y,6,1,.8),(1.,dict(proposals=5,max_recall=.5)))

    def test_labels_outside_training_cannot_change_order(self):
        x = np.eye(10)
        y = np.ones((10,1))
        keep = np.arange(10)<4
        a,w = scores(x,y,keep,True)
        y[~keep] = 0
        b,_ = scores(x,y,keep,True)
        np.testing.assert_array_equal(a,b)
        self.assertEqual(w,66)
        self.assertEqual({split(str(k)) for k in range(100)},{"train","calibrate","assess"})

    def test_accounting(self):
        data = json.loads((HERE/"screen.json").read_bytes())
        parts = data["parts"]
        for k,v in zip(("proposals","dialogues","correct","nonempty"),(5518,2482,1249,7462)):
            self.assertEqual(sum(p[k] for p in parts.values()),v)
        t = parts["assess"]
        for record in data["policies"].values():
            a = record["assessment"]
            n = a["proposals"]
            self.assertEqual(n+a["withheld"],t["proposals"])
            self.assertEqual(a["actual_nonempty"],t["nonempty"])
            self.assertEqual(n,a["correct"]+a["wrong"])
            self.assertEqual(a["net"],5*a["correct"]-4*n)
            self.assertAlmostEqual(a["random_net"],n*(5*t["correct"]/t["proposals"]-4))
            self.assertLess(record["oracle_threshold"]["max_recall"],.10)
            self.assertFalse(a["passed"])
        self.assertFalse(data["passed"])
