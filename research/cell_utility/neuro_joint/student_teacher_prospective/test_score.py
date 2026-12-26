from unittest import TestCase
from . import score as z

np=z.np


class Assign(TestCase):
    def test_share(self):
        paths={j:np.zeros(64*z.d.BATCH,dtype=np.uint8) for j in z.TAGS}
        paths[75][33]=2
        paths[90][33]=2
        paths[90][103]=2
        i=np.array([33*48,33*48+1,103*48])
        y=np.array([[54,0],[0,54],[0,511]],dtype=np.int64)
        gains=np.array([50832,50832,-2],dtype=np.int64)
        report=z.assign(paths,i,y,gains)
        self.assertEqual(report[90][0][0],[0,1,1,1])
        self.assertEqual(report[90][0][1],[2,1,1,1])
        self.assertEqual(report[75][1]["down"],1)
        self.assertEqual(report[90][1]["up"],2)
        self.assertEqual(report[0][1]["changed"],0)

    def test_none(self):
        blank={j:np.zeros(64*z.d.BATCH,dtype=np.uint8) for j in z.TAGS}
        e=np.zeros(0,dtype=np.int64)
        result=z.assign(blank,e,e.reshape(-1,2),e)
        self.assertEqual(len(result[75][0]),z.d.BATCH)
        self.assertEqual(sum(result[90][1].values()),0)
