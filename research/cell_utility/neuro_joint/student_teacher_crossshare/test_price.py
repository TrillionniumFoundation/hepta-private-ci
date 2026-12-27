import unittest
import numpy as np
from .price import Game, KEYS, TRIPLE, FEWER, optimize, integer_evaluate


class Subset(unittest.TestCase):
    def test_counterexample(self):
        table=np.zeros((len(KEYS),5),dtype=np.int64)
        table[TRIPLE[0]]=[58,736,7264,12204,192456]
        table[FEWER[0]]=[48,407,3374,2896,56140]
        table[FEWER[1]]=[57,744,3753,0,0]
        task=np.zeros(len(KEYS),dtype=np.int64)
        task[TRIPLE[0]]=1
        case=Game(table,task)
        result=optimize([case])
        self.assertEqual(result["any"]["margin"],"409/337")
        self.assertEqual(result["any"]["zero"],1)
        self.assertEqual(result["clean"]["margin"],"0")

    def test_larger_than_int64(self):
        p=2**120+1
        q=dict(margin="1",price=["1/"+str(p),"0","0","0"])
        result,goal=integer_evaluate(np.array([[1,1,0,0,0]]),q)
        self.assertEqual(result[0],p-1)
        self.assertEqual(goal,p)
