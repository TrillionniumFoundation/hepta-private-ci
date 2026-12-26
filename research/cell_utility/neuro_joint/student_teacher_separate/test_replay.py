from unittest import TestCase
from . import replay as r


class Bins(TestCase):
    def test_cuts(self):
        edges=[-1070,-200,-100,0,100,200,1069]
        keys=[0,1,870,871,1070,1071,2139,2140]
        result=r.classify(keys,edges)
        self.assertEqual([result[k] for k in keys],[0,1,1,2,3,4,6,7])
        self.assertEqual(r.index_pair(871,2140,result,list(range(64))),23)
        self.assertEqual(r.index_pair(2140,871,result,list(range(64))),58)
