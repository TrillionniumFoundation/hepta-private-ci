"""Exact causal and mass tests against the independent reverse search."""
import math,unittest
import numpy as np
from .read import Reader,reference,score,chunk,static
from .crosscheck import independent,count_table

class TestMemory(unittest.TestCase):
    def setUp(self):
        data=[b'abababax',bytes(range(20)),b'zzzzazzz']
        self.table=reference(data)
        self.ref=count_table(data)

    def test_probability(self):
        r=Reader(self.table)
        for x in b'abababaaxabab':
            r.feed(x)
            f=r.issue()
            rows=np.array([score(self.table,f,y) for y in range(256)])
            np.testing.assert_allclose(np.exp(-rows).sum(0),1.,rtol=1e-13)
            self.assertEqual(r.issue(),f)

    def test_target_cannot_change_past(self):
        x=b'abababzababy'
        a=chunk(self.table,x+b'X')
        b=chunk(self.table,x+b'Y')
        np.testing.assert_array_equal(a[:-1],b[:-1])

    def test_repeated_keys(self):
        for text in [b'a'*385,b'abba'*96,b'ababab'*62]:
            v=chunk(self.table,text)
            for j in (1,3,6,8,12,77,282,len(text)-1):
                expected=independent(self.ref,text[:j],text[j])
                np.testing.assert_allclose(-np.log(expected),v[j-1],atol=3e-13)

    def test_erasure(self):
        msg=b'abba'*80
        a=chunk(self.table,msg,b'abba'*16)
        b=chunk(self.table,msg,b'zzza'*16)
        np.testing.assert_array_equal(a[5:,0],b[5:,0])
        self.assertGreater(float(abs(a[256:,1]-b[256:,1]).max()),1e-8)

if __name__=='__main__':unittest.main()
