import unittest

from . import actions as a,score


class Project(unittest.TestCase):
    def test_longest(self):
        h = 640
        features = (h,1,2)
        levels = [({h:3},{h:2}),({1:1},{1:1}),({2:2},{})]
        self.assertEqual(a.policies(features,levels,(1,3)),(2,1,1,3,True))

    def test_coarse(self):
        fit = ((0,8),{}, {},{10:(1,5)})
        self.assertEqual(a.coarse([fit],10),(0,1))
        self.assertEqual(a.coarse([fit],11),(0,0))

    def test_rate(self):
        witness = ((3,12),{},{},{})
        self.assertEqual(a.coarse([witness],1),(1,0))
        data = {"one":[((1,1,1,0,False),2),((2,0,0,0,True),1)]}
        groups = {"ART/three":1,"AAR/three":2,"T/three":3}
        record = score.evaluate(score.fold(data,groups))
        self.assertEqual(record["metrics"][score.PRIMARY][0],2)
        self.assertEqual(record["metrics"][score.BASE][0],-0.5)
        self.assertEqual(record["metrics"][score.ISOLATED][0],0.75)
        self.assertFalse(record["decision"]["strong"])
