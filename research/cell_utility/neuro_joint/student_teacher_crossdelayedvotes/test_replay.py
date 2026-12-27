import unittest
from struct import pack
from .actions import Client, QUOTAS
from .score import learns, QUOTAS as catalog
from .report import summarize
import numpy as np


class Replay(unittest.TestCase):
    def test_paths(self):
        self.assertEqual(catalog,QUOTAS)
        closed=[(t<<14|j,9+j%4) for t in range(3) for j in range(24)]
        for q in ((0,0,1),(6,0,6),(8,2,2),(6,4,2)):
            data=[(False,[],closed)]
            for i in (0,1,2):
                history=[(t<<14|(23+i-j),9+(23+i-j)%4,(j+t)%2) for t in range(3) for j in range(q[t])]
                actual=[(t<<14|(24+i),9+i%4) for t in range(3)]
                data.append((True,history,actual))
            student=Client(q,True)
            predictor=learns(data)
            for _,history,queries in data:
                packet=bytes([len(history)])+b"".join(pack("<HBH",sid,y,h) for sid,h,y in history)
                student.receipt(packet)
                self.assertEqual([student.decide(h) for _,h in queries],next(predictor))
                student.close(queries)
            self.assertEqual(student.invoice(),next(predictor))

    def test_filters(self):
        outcomes=np.zeros((2,454,12,4),dtype=np.int64)
        fees=np.zeros((2,454,16),dtype=np.int64)
        outcomes[:,catalog.index((8,2,2)),11,0]=[7,8]
        outcomes[1,catalog.index((8,2,2)),11,1]=1
        summary=summarize(outcomes,fees)
        self.assertEqual(summary["all"]["exact"][0][2][0],7)
        self.assertEqual(summary["all"]["exact"][1][2][0],0)
