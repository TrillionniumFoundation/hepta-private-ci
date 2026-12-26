from unittest import TestCase

import numpy as np

from . import stress as s
from ..student_teacher_coldmeta.test_probe import blocks


class Change(TestCase):
    def test_index(self):
        inputs=blocks()
        workers={i:s.w.Owner(i,v) for i,v in inputs.items()}
        idx=s.Index(workers)
        base,sites=idx.evaluate(idx.rate)
        best=min(s.p.ALL,key=lambda k:(base[k],k))
        unchanged=s.examine(idx,best,base,sites,7,0,np.zeros(s.w.SIZE,dtype=np.int32))
        self.assertEqual(unchanged["needs_check"],0)
        self.assertEqual(unchanged["regret"],0)
        for i in (2,7,20,11):
            delta=-np.array(workers[i].bases[0],dtype=np.int32)
            result=s.examine(idx,best,base,sites,i,0,delta)
            self.assertEqual(bool(result["needs_check"]),i!=2)
            updated=idx.update(i,0,delta)
            cold=idx.evaluate(updated)[0]
            original=workers[i].bases[0]
            workers[i].bases[0]=[0]*s.w.SIZE
            try:
                for choice in (best,s.p.ZERO,(0,4,1)):
                    self.assertEqual(cold[choice],s.m.m.x.cold(workers,s.p.order(choice),range(3)))
            finally:
                workers[i].bases[0]=original

    def test_limits(self):
        for value in (-1,32768):
            with self.assertRaises(ArithmeticError):
                s.price(np.full(s.w.SIZE,value,dtype=np.int32))
