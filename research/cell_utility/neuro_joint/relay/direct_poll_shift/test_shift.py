from datetime import datetime,timedelta
import unittest
from ..direct_tick_fold.codec import pack
from ..direct_queue.test_queue import mock
from .transfer import pooled,study,independent,together,WEAK,F


def trial():
    start = datetime(2026,1,1)
    src = [start+timedelta(seconds=j) for j in range(12)]
    dst = [start+timedelta(seconds=j+9) for j in range(12)]
    left,right = [],[]
    for k in (0,1):
        left.append((1,[(("poll",8,2),[(0,0,0,0)],pack(1,[(0,1)] if k else [],True)),
                        (("assign",8,2),[(0,3,1,8)],None)]))
        right.append((1,[(("poll",0,2),[(0,0,0,0)],bytes([k])),
                          (("assign",0,k),[(0,2,1,0),(5*k,2,1,1)],None)]))
    return dict(times=src,grid=left),dict(times=dst,grid=right)


class Test(unittest.TestCase):
    def test_split(self):
        groups = pooled(dict.fromkeys(range(33)),dict.fromkeys(range(33,50)))
        self.assertEqual([tuple(map(len,x)) for x in groups.values()],[(8,9),(8,9),(8,8)])
        self.assertEqual({k for peers in groups.values() for g in peers for k in g},set(range(50)))
        with self.assertRaises(ValueError):
            pooled(dict.fromkeys(range(33)),dict.fromkeys(range(17)))

    def test_dependence(self):
        a,b = trial()
        same = together(a,b,"grid",False)
        self.assertEqual(same["local"],[(0,0),(6,5)])
        self.assertEqual(same["delays"][0]["return"]["hull"],[(0,0),(3,5)])
        self.assertEqual(same["delays"][0]["return"]["ceiling"],F(3,2))
        self.assertEqual(same["delays"][0]["poll"]["ceiling"],0)
        self.assertEqual(same["delays"][1]["return"]["ceiling"],0)
        self.assertEqual(independent(a,b,False)["hull"],[(0,0),(12,10)])

    def test_weighted_product(self):
        a,b = trial()
        a["grid"][0] = (11,a["grid"][0][1])
        b["grid"][1] = (2,b["grid"][1][1])
        self.assertEqual(independent(a,b,True)["hull"],[(0,0),(108,120)])

    def test_mock(self):
        data = mock([(1,2),(3,4),(5,9),(10,11)],(0,0,1,0))
        tasks = {k:data["a"] for k in range(4)}
        a,b = (tasks,{k+4:v for k,v in tasks.items()})
        left,right = [study((a,b),WEAK,order) for order in (False,True)]
        self.assertEqual(left,right)
        self.assertEqual(left["independent"]["cases"],25)
