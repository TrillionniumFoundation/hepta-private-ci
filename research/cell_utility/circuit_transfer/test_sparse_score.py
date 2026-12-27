import unittest
import numpy as np
import sparse_score as s


class IntegerScores(unittest.TestCase):
    def setUp(self):
        g = np.random.default_rng(22011)
        self.z = g.integers(-124,125,size=(13,64),dtype="i8")
        self.z[:,-1] = 31
        self.p = g.integers(-5000000,5000001,size=(64,60),dtype="i8")
        self.w = g.integers(-1000000,1000001,size=(2080,60),dtype="i8")

    def test_direct_integer(self):
        a = s.scores(self.z,self.p,self.w)
        for n in (0,3,12):
            v = self.z[n].tolist()
            for j in (0,59):
                p = sum(int(x)*y for x,y in zip(self.p[:,j],v))
                u = sum(int(t)*v[i]*v[r]*(1 if i==r else 2)
                        for t,i,r in zip(self.w[:,j],*s.TRI))
                self.assertEqual(a[n,j],sum(x*x for x in v)*p+31*u)

    def test_levels(self):
        exact = s.scores(self.z,self.p,self.w)
        tag = s.version(self.p,self.w,7,1,4)
        for b in s.LEVELS:
            quant = s.quantize(self.w,b)
            payload = s.pack_index(self.p,quant,b,tag,7,1)
            with self.assertRaises(ValueError):
                s.unpack_index(payload,(tag,7,b,2))
            pp,a = s.unpack_index(payload,(tag,7,b,1))
            _,lo,hi = s.interval(self.z,pp,a)
            self.assertTrue(np.all((lo<=exact)&(exact<=hi)))
            actions,cost = s.replay_wire(self.z,pp,self.w,tag,lo,hi,4)
            self.assertTrue(np.array_equal(actions,exact.argmax(axis=1)))
            self.assertEqual(cost,s.dispatch(s.admit(lo,hi),4).sum()*155)

    def test_ties_and_faults(self):
        order = s.owners(4)
        key = b"v"*32
        other = b"o"*32
        z = np.zeros(60,dtype="i8")
        def packet(site,k,v=0,d=key):
            return s.REPLY.pack(d,0,site,k,v)
        a,b = packet(0,0),packet(1,15)
        get = lambda seq:s.collect(seq,key,0,[0,1],order,z,z)
        self.assertEqual(get([b,a]),0)
        for case in ([a],[a,a,b],[packet(1,15,d=other),a],[packet(0,15),b],
                     [packet(0,0,2),b],[a,b[:-1]],[s.REPLY.pack(key,4,1,15,0),a]):
            with self.assertRaises(ValueError):
                get(case)
        self.assertTrue(s.admit(z[None],z[None]).all())

    def test_domain(self):
        self.z[0,0]=125
        with self.assertRaises(ValueError):
            s.features(self.z)
        with self.assertRaises(ValueError):
            s.weights(np.ones((64,60))*20,np.zeros((4096,60)))
        with self.assertRaises(ValueError):
            s.owners(5)
