import unittest
import numpy as np
from .prices import Scene,GROUP,MINOR,choose
from .score import SIZE


class Games(unittest.TestCase):
    def test_cross(self):
        x=np.zeros((SIZE,6),dtype=np.int64)
        x[GROUP[0]]=[1,719,1624,12632,38144,719584]
        x[MINOR[0]]=[0,737,2136,10776,0,0]
        x[MINOR[1]]=[0,712,1182,10016,10152,217068]
        x[MINOR[2]]=[1,700,1182,10016,10152,217068]
        # Other all-zero candidates would beat a negative gap if all rivals
        # could be priced away. Give them the same cost as the example.
        x[GROUP[1:],2:]=x[GROUP[0],2:]
        x[GROUP[2:],0]=1
        scene=Scene(x)
        self.assertEqual(len(scene.rows),3)
        r=choose([scene])
        self.assertEqual(r["any"]["margin"],"-2186/477")
        self.assertEqual(r["strict"]["margin"],"-345149/477")

    def test_zero(self):
        x=np.zeros((SIZE,6),dtype=np.int64)
        answer=choose([Scene(x),Scene(x)])
        self.assertEqual(answer["strict"]["margin"],"0")
        self.assertEqual(answer["cuts"],{})
