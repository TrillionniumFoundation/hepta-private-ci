from fractions import Fraction as Q
from unittest import TestCase

from . import evaluate as e

f,np,m,u = e.f,e.np,e.m,e.u


class Match(TestCase):
    def test_endpoints(self):
        local = np.zeros((1,m.P,f.r.WIDTH),dtype=np.uint16)
        full = np.zeros((1,m.P,2),dtype=np.uint16)
        data = np.zeros((1,m.P,len(f.K),2),dtype=np.uint16)
        local[:,:,u.METHODS.index(u.SOLO)] = data[:,:,0,0] = 55
        local[:,:,len(u.METHODS)+u.MODES.index(u.SOLO)] = data[:,:,0,1] = 3
        full[:,:,0] = data[:,:,-1,0] = 101
        full[:,:,1] = data[:,:,-1,1] = 2
        f.endpoints(data,local,full)
        for j in (0,-1):
            for word in (0,1):
                altered = data.copy()
                altered[0,12,j,word] += 1
                self.assertRaises(ArithmeticError,f.endpoints,altered,local,full)

    def test_ordering(self):
        model,*_ = f.sources()
        models = {v:f.a.lookup(model["degree"][str(v)]["lookup"]) for v in f.K if v}
        rng = np.random.default_rng(127)
        mass = rng.random((48,96)).astype(f.k.F)
        weighted = rng.integers(-1000,1000,size=(48,7,96),dtype=np.int64)
        peers = {v:rng.integers(0,v+1,size=48) for v in f.K}
        chosen,_ = f.choose(mass,weighted,peers,models,0)
        for j in range(1,len(f.K)):
            rotated,_ = f.choose(mass,weighted,peers,models,j)
            self.assertTrue(np.array_equal(rotated,chosen))
        local = f.b.rounded(mass/mass.sum(axis=1,keepdims=True))
        self.assertEqual(chosen[:,0].tolist(),[f.b.best(v)[0] for v in u.amounts(local,weighted)])

    def test_costs(self):
        ledger = {str(k):f.forest.ledger(k,128) for k in f.K}
        scale = m.P*128*10**9
        clock = {str(k):dict(cpu=scale) for k in f.K}
        clock["flags"] = dict(cpu=scale)
        clock["tree"] = {str(k):dict(cpu=scale*(k>0),children=2*scale*(k>0),wall=0) for k in f.K}
        local = e.network(clock,ledger,0)
        self.assertEqual(local["cpu"],1)
        for k in f.K[1:]:
            peer = e.network(clock,ledger,k)
            comparison = e.difference(peer,local,Q(1))
            self.assertEqual(peer["unicast"],k)
            self.assertEqual(comparison["break_even"]["cpu"],"1/4")
            self.assertEqual(Q(comparison["break_even"]["wire"])*peer["wire"],1)
