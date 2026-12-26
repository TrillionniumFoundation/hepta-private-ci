import unittest
from .trace import derive,extra,outcome,sample_edge,F
from .solver import np,grad,direct,update,solve,choose,stack,loss,reference,bounds,statistics
from .fit import fit


class Learner(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(81)
        self.parts = [(rng.normal(size=(15,5)), rng.normal(size=15),
                      rng.integers(2,size=15).astype(float)) for _ in range(8)]

    def test_separate(self):
        a = [tuple(x[:5] for x in p) for p in self.parts]
        b = [tuple(x[5:] for x in p) for p in self.parts]
        _,prior = direct(a)
        head,frames,out,_ = fit(self.parts,b,prior)
        self.assertLess(out["max_removed"],1.e-10)
        self.assertLess(out["increment_error"],1.e-10)
        self.assertEqual(out["bytes_per_round"],8*8*20)
        single,_ = direct([stack(self.parts)])
        self.assertTrue(np.allclose(single,head["direct"],rtol=0,atol=1.e-12))

    def test_bp(self):
        x,z,y = stack(self.parts)
        v = np.arange(5)*.125
        a = grad(x,z,y,v)
        h = 1.e-5
        for j,w in enumerate(np.eye(5)):
            d = (loss(x,z,y,v+h*w)-loss(x,z,y,v-h*w))/(2*h)
            self.assertAlmostEqual(d,a[j],7)
        self.assertLess(bounds((x,z,y),reference((x,z,y)))["gap_upper"],1.e-10)

    def test_direction(self):
        for k in (4,5):
            for b in (True,False):
                self.assertEqual(outcome(k,b),float(k==5 if b else k==4))
            self.assertEqual(choose(k,0.,np.ones(2),np.zeros(2)),k)
        with self.assertRaises(ValueError):
            outcome(0,True)
        with self.assertRaises(ValueError):
            choose(1,0.,np.ones(2),np.zeros(2))
        with self.assertRaises(ValueError):
            solve(np.ones(5),3)

    def test_seeds(self):
        seed = "8c"*32
        self.assertEqual(len({derive(seed,"node-"+str(i)) for i in range(8)}),8)
        with self.assertRaises(ValueError):
            derive(seed.upper(),"node-0")
        rng = np.random.default_rng(2)
        for _ in range(8):
            self.assertEqual(sample_edge([F(0),F(2),F(0)],rng),1)

    def test_no_future_observation(self):
        pub = dict(duration=[1]*6,drive=[1]*6)
        s = dict(tick=1,history=[])
        self.assertEqual(len(extra(pub,s)),12)
        s["history"].append(dict(observation_tick=2,observation=0,reliability=.6))
        with self.assertRaises(ValueError):
            extra(pub,s)

    def test_invalid(self):
        x,z,y = self.parts[0]
        y[0]=2.
        with self.assertRaises(ValueError):
            statistics((x,z,y))
