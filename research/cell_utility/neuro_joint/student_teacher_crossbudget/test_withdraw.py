import unittest
from fractions import Fraction as F
import numpy as np
from .withdraw import key,ORDER,variants,compare,INDICES


class Removal(unittest.TestCase):
    def test_subset(self):
        for index,entry in enumerate(ORDER):
            if all(entry[2]):
                self.assertEqual(variants(index)[-1],index)
                for j in (3,5,6):
                    candidate=key(variants(index)[j-1])
                    self.assertEqual(sum(x>0 for x in candidate[2]),2)
                    self.assertTrue(all(x in (z,0) for z,x in zip(entry[2],candidate[2])))

    def test_silent_and_zero_price(self):
        entries=np.zeros((len(ORDER),6),dtype=np.int64)
        subject=INDICES["full","H",(1,3,20),"pure"]
        entries[subject,0]=28
        fees=(1,np.zeros(4,dtype=object))
        self.assertEqual(compare(fees,entries,subject,[F(0)]*4),(28,"silent"))
        other=variants(subject)[4]
        entries[other,0]=28
        self.assertEqual(compare(fees,entries,subject,[F(0)]*4)[0],0)
