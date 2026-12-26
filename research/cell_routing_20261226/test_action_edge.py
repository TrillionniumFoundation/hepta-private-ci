import unittest

import numpy as np

from action_edge import (ALL,BITS,Control,MASKS,choose,control,family,live,NONE,SEED)
from method_data import Encoder,HISTORY,Q,WIDTH
from method_eval import timeline
from test_method_model import example


class Edge(unittest.TestCase):
    def test_all_65536(self):
        rng = np.random.default_rng(SEED)
        n,m = 24,5
        g = np.repeat(np.arange(n),m)
        y = rng.integers(4,size=len(g))
        gate = np.ones(len(g),bool)
        gate[5] = False
        gate[21] = False
        prev = np.full(len(g),4)
        prev[g==np.roll(g,1)] = np.roll(y,1)[g==np.roll(g,1)]
        z = rng.integers(4,size=(len(g),5))
        base = y.copy()
        alter = np.flatnonzero(rng.integers(3,size=len(g))==0)
        base[alter] = (base[alter]+1)%4
        z[alter,prev[alter]] = y[alter]
        key = rng.integers(16,size=len(g))
        eligible = gate&(np.arange(len(g))%m!=0)
        eligible[6] = False
        weight = (1<<key)*eligible
        c = Control(gate,base,key,eligible,weight,np.bincount(key[eligible],minlength=16),[],None)
        f = family(g,y,c,z[np.arange(len(g)),prev])
        actual = np.zeros(1<<16,int)
        logged = actual.copy()
        cost = actual.copy()
        for s in range(n):
            last = np.full(len(MASKS),4)
            ok = np.ones(len(MASKS),bool)
            for j in range(s*m,(s+1)*m):
                ask = (MASKS&weight[j])!=0
                if gate[j]:
                    last = np.where(ask,z[j,last],base[j])
                    ok &= last==y[j]
                    logged += np.where(ask,z[j,prev[j]],base[j])==y[j]
                    cost += ask
                else:
                    ok[:] = False
            actual += ok
        np.testing.assert_array_equal(actual,f.complete)
        np.testing.assert_array_equal(logged,f.logged)
        np.testing.assert_array_equal(cost,f.cost)
        for k in [1,2,3,8]:
            ids = [i for i,v in enumerate(cost) if k*v<=cost[-1]]
            expected = min(ids,key=lambda i:(-actual[i],cost[i],i.bit_count(),i))
            self.assertEqual(choose(f,"1/"+str(k),"dialogue")["mask"],expected)

    def test_conflict(self):
        n = 5
        g = np.array([0,0,1,1,2])
        baseline = np.array([1,0,0,0,0])
        active = np.array([0,1,0,0,1])
        e = np.array([True,True,True,True,False])
        c = Control(np.ones(n,bool),baseline,np.zeros(n,int),e,e.astype(int),
                    np.array([4]+[0]*15),[],None)
        f = family(g,np.zeros(n,int),c,active)
        self.assertEqual(f.summary["conflict"],1)
        self.assertTrue((f.complete==2).all())
        self.assertEqual(choose(f,"1","dialogue")["mask"],0)

    def test_only_read_if_selected(self):
        cat = example()
        contexts = [(("room",),(),(),()),(("taxi",),(),(),()),((),(),(),()),
                    (("taxi",),(),(),()),(("room",),(),(),())]
        x = Encoder(cat).encode(contexts)
        w = np.zeros(85,np.int64)
        w[0] = 1<<36
        p = np.zeros(WIDTH)
        p[-HISTORY+4] = 1
        group = np.array([0,0,0,1,1])
        depth = np.array([0,1,2,0,1])
        gate = np.array([True,False,True,True,True])
        c = control(x,group,depth,cat,gate,w,[1,2,3])
        a,u = live(x,group,c,[p],ALL)
        b,v = live(x,group,c,[p],0)
        np.testing.assert_array_equal(a,[0,NONE,0,2,2])
        np.testing.assert_array_equal(b,[0,NONE,0,2,0])
        np.testing.assert_array_equal(u,[False,False,True,False,True])
        self.assertEqual(v.sum(),0)
        with self.assertRaises(ValueError):
            live(x,group,c,[p],ALL+1)
