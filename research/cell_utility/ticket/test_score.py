from unittest import TestCase
import numpy as np
from .score import summarize,group,bounds,masks


class Counting(TestCase):
    def test_whole(self):
        z=group(np.array([0,1,2,0,10]),np.array([0,1,1,1,2]),np.array([0,2,5]))
        self.assertEqual(summarize(z),dict(rows=2,complete=1,correct=2,steps=5,api_correct=1,
                                            calls=3,false_calls=1,unknown=1))
        self.assertEqual(masks({"b"},["b","c","c","x"]).tolist(),[False,True,False,True])

    def test_paired(self):
        x=np.array([[1,1,1,1,1],[1,1,1,1,1]])
        y=np.array([[0,0,1,0,1],[0,0,1,0,1]])
        self.assertEqual(bounds(x,x,y)["gates"],[False,True,True])
        self.assertEqual(bounds(x,y,x)["lower"],[1.,0.,0.])
        self.assertEqual(bounds(y,x,x)["gates"],[False,False,False])
