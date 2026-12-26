from unittest import TestCase

from . import forest as f

np=f.np


class Edges(TestCase):
    def test_nested(self):
        previous = f.neighbors(0)
        fees = []
        for k in f.a.DEGREES:
            mask=f.neighbors(k)
            self.assertTrue((mask>=previous).all())
            self.assertTrue((mask.diagonal()==0).all())
            previous=mask
            fees.append(f.ledger(k,128)["tree"]//128)
        self.assertEqual(fees,[0,48,72,84,90,93,94])

    def test_live(self):
        bits = np.random.default_rng(12).integers(0,2,size=(256,48),dtype=np.uint8)
        bits[:f.P] = np.eye(f.P,dtype=np.uint8)
        bits[-2,:] = 0
        bits[-1,:] = 1
        with f.compiled() as (exe,info):
            for k in f.a.DEGREES:
                result,timing = f.run(exe,bits,k)
                self.assertTrue((result[:f.P]==f.neighbors(k).T).all())
                self.assertTrue((result[-1]==k).all() and (result[-2]==0).all())
