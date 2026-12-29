import json
import unittest

import numpy as np

from .readout import advisory,event


class Policy:
    def score(self,obs,fee,legal):
        scores = np.array([[.5,.2,.9,.4]])
        return scores,scores


class Input(unittest.TestCase):
    def setUp(self):
        self.base = dict(fee=[.25]*4,allowed=[True,False,False,True],last=None)

    def test_causality(self):
        with self.assertRaises(ValueError):
            event(1,self.base)
        nxt = dict(self.base,last=0)
        with self.assertRaises(ValueError):
            event(0,nxt)
        obs,_,_ = event(4,nxt)
        np.testing.assert_array_equal(obs,[[0,0,0,-1]])
        with self.assertRaises(ValueError):
            event(0,dict(self.base,last=[0,1,1,1]))

    def test_veto(self):
        rows = [self.base,dict(self.base,last=1,allowed=[False]*4),self.base]
        self.assertEqual([r["suggestion"] for r in advisory(Policy(),map(json.dumps,rows))],[1,0,1])
        for k in (dict(allowed=[1]*4),dict(fee=[np.nan]*4),dict(fee=[0.]*4),dict(seed=3)):
            with self.assertRaises(ValueError):
                event(0,dict(self.base,**k))
