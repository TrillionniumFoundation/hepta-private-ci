from unittest import TestCase

from . import evaluate as e

r,np,m = e.r,e.r.np,e.m


class Online(TestCase):
    def test_first(self):
        codes = np.zeros((m.P,r.s.N),dtype=np.int32)
        line = np.arange(m.N,dtype=np.int32)
        entry = (np.array([2,0,0,0,-1],dtype=np.int32),line,600)
        result = r.decide(entry,codes)
        self.assertEqual(result["first"],[88]*m.P)
        codes[0,88:] = 4
        codes[1,:] = 4
        changed = r.decide(entry,codes)
        self.assertEqual(changed["first"][0],88)
        self.assertEqual(changed["first"][1],0)

    def test_delta(self):
        self.assertEqual(e.crossings([0,2,0,10,15],[5,0,0,8,16]),
                         dict(earlier=2,later=2,same=1,gained=1,lost=1))
