from unittest import TestCase
from . import replay as r


class Covariance(TestCase):
    def test_segments(self):
        n=r.np.arange(1024)
        alt=n+4096
        for k in r.CUT:
            answer=r.combine(n,alt,k)
            self.assertTrue((answer==n+(n%64>=k)*4096).all())
        for length in r.LENGTHS:
            self.assertTrue((r.blocks(n,length)==n-n%length).all())

    def test_exit(self):
        mask=r.np.array([1,3,4,2,2,2]+[0]*58)
        score=r.np.ones((64,48),dtype=r.np.int64)
        start=r.section(mask,score,0,4)
        later=r.section(mask,score,4,64)
        self.assertEqual(start["active"],1)
        self.assertEqual(later["active"],2)
        self.assertEqual(later["exits"],1)
        self.assertEqual(start["probes"],3)
        self.assertEqual(start["wire"]+later["wire"],870)
