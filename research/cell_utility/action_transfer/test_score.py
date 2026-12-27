import numpy as np
import unittest
from .events import D
from .score import rollout,unique,count


class Rollout(unittest.TestCase):
    def test_wrong_then_correct(self):
        # Predict class 1 at start and after 1, otherwise 0.
        w = np.zeros((D+2+2+16+1,2))
        w[D+1:D+3,1] = 1
        data = dict(x=np.zeros((4,D)),sizes=np.array([2,2]),y=np.array([0,0,1,1]))
        free,given = rollout(data,(w,),np.array([0,1]),2)
        self.assertEqual(free.tolist(),[1,1,1,1])
        self.assertEqual(given.tolist(),[1,0,1,1])
        for y in (free,given):
            self.assertEqual(count(data,y,np.array([True,True]),2)["complete"],1)

    def test_unknown(self):
        data = dict(x=np.zeros((3,D)),sizes=np.array([2,1]),y=np.array([-1,0,2]))
        w = np.zeros((D+2+2+16+1,2))
        free,given = rollout(data,(w,),np.array([0,1]),3)
        self.assertEqual(free.tolist(),[0,0,0])
        c = count(data,free,np.array([True,True]),3)
        self.assertEqual((c["complete"],c["hits"],c["correct"]),(0,0,1))

    def test_repeated(self):
        k = np.array([bytes([i])*32 for i in [0,1,1,0,2]],dtype="V32")
        mask,prior = unique(dict(hashes=k),k[:1])
        self.assertEqual(mask.tolist(),[False,True,False,False,True])
        self.assertEqual(prior,2)
