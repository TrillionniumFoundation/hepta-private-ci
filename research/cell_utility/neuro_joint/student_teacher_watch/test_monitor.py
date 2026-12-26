from unittest import TestCase

from . import monitor as m
from ..student_teacher_likelihood.test_device import synthetic

np=m.np


class Reuse(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context=m.compiled()
        dll,_=cls.context.__enter__()
        cls.model=synthetic(dll)

    @classmethod
    def tearDownClass(cls):
        cls.context.__exit__(None,None,None)

    def test_drawdown(self):
        ranks=np.zeros((64,2),dtype=np.uint16)
        tags=np.full_like(ranks,3,dtype=np.uint8)
        tags[::32]=2
        ranks[1::4]=2
        ranks[3::4]=2
        ids=np.where(tags[:,0]==2,1,ranks[:,0])
        for rule,expected in ((m.spec(32,m.HARD,1),[1,2]+[0]*30),
                              (m.spec(32,m.MONITOR,4),[1,2,2,2]+[0]*28),
                              (m.spec(32,m.STATIC,0),[1]+[2]*31)):
            needed,used=m.apply(self.model,rule,ranks,tags,np.ones_like(tags))
            self.assertEqual(needed[:,1].tolist(),expected*2)
            self.assertTrue(np.array_equal(used,np.where(needed==2,2,0)))
            self.assertEqual(m.reference(self.model,rule,ids).tolist(),expected*2)

    def test_barrier_fault(self):
        shape=(128,48)
        ranks=np.full(shape,19599,dtype=np.uint16)
        tags=np.zeros(shape,dtype=np.uint8)
        ready=np.ones_like(tags)
        ready[5]=0
        needed,used=m.apply(self.model,m.spec(32,m.MONITOR,8),ranks,tags,ready)
        self.assertEqual(needed[:64,0].tolist(),[1]+[2]*5+[0]*58)
        self.assertEqual(used[:64,0].tolist(),[0]+[2]*4+[0]*59)
        self.assertEqual(used[64:,0].tolist(),([0]+[2]*31)*2)
        for cfg in (b"\x01\x00\x00\x02",b"\x00\x00\x20\x02",b"\xff\xff\x20\x01"):
            with self.assertRaises(ArithmeticError):
                m.apply(self.model,cfg,ranks,tags,ready)
