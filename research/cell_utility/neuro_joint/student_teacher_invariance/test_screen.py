from unittest import TestCase
from . import screen as s

np=s.np


class Sufficient(TestCase):
    def test_different(self):
        weights=np.ones((48,96),dtype=s.model.l.F)
        alternatives=np.zeros((48,7,96),dtype=np.int64)
        alternatives[:,0,:]=11
        alternatives[:,1,:48]=20
        arms=s.model.select(weights,alternatives)
        self.assertEqual(arms.tolist(),[0]*48)
        peers=np.ones((48,96))
        peers[:24,48:]=0.25
        yes,no=s.screen(s.codebook(weights,alternatives,arms),peers)
        self.assertTrue(yes[:,24:].all() and no[:,:24].all())
        self.assertFalse((yes&no).any())
        cases=s.trace((yes,no),list(range(48)),list(range(48)))
        result=s.check_examples(cases,weights,peers.astype(weights.dtype),alternatives,arms)
        self.assertEqual(result,dict(same=1,different=1,unknown=0,unknown_changed=0))

    def test_quantization_boundary(self):
        weights=np.ones((2,96),dtype=s.model.l.F)
        alternatives=np.zeros((2,7,96),dtype=np.int64)
        alternatives[0,0,:48]=1<<40
        alternatives[0,0,48:]=-(1<<40)
        alternatives[0,0,0]+=1
        arms=np.array([-1,-1])
        yes,no=s.screen(s.codebook(weights,alternatives,arms),np.ones((2,96)))
        self.assertFalse(yes[0].any() or no[0].any())
        self.assertTrue(yes[1].all())

    def test_weight(self):
        counts=[i*(s.k.SCALE//256) for i in range(16)]
        table=s.lookup(counts)
        checks=np.array([[0,255],[1,128],[255,255]],dtype=np.uint8)
        moved=s.measure(checks,table)
        self.assertEqual(moved.tolist(),[sum(range(8,16))*s.WIDTH//256,15*s.WIDTH//256,
                                         sum(range(16))*s.WIDTH//256])
