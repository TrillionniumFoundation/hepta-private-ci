from unittest import TestCase

from . import train as a

g,np,m,k,b = a.g,a.np,a.m,a.k,a.b


class Control(TestCase):
    def test_simulation(self):
        rng = np.random.default_rng(3)
        samples = rng.integers(0,a.p.l.SHORT*a.u.a.VALUES,
                               size=(10,96),dtype=np.uint32)
        line = np.zeros((m.K,512),dtype=np.int32)
        steps = np.stack([a.p.l.steps(rate) for rate in a.x.RATES])
        plan = a.p.Plan(line,steps,None,None)
        table = b.Curves(plan,[np.arange(a.q.c.LIMIT)%10]*7,[np.arange(10)+7000]*7,[samples]*7)
        with g.library() as (draw,cc), k.library() as (fn,info):
            masses = np.random.default_rng(91).integers(0,101,size=(288,132,4),dtype=np.uint64)
            masses.sort(axis=2)
            args = (draw,(100,masses),53,a.t.HIDDEN,2,table,fn)
            first,result,phases = a.panel(*args)
            second,other,_ = a.panel(*args)
            self.assertEqual(first.shape,(48,512))
            self.assertEqual(result.shape,(48,11))
            self.assertTrue((first==second).all() and (result==other).all())
            self.assertIn("peer_posterior",phases)
