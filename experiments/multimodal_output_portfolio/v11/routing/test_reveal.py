import unittest
from budget import *
from native import record,dispatch,HERE
from sharing import solve

class TestPaid(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p,w=law()
        cls.p=p[0]
        cls.t=tables(w)[1][0]
        cls.b=stops(cls.p,cls.t,[.02])

    def test_reductions(self):
        pure,_=solve(self.p,self.t,.02)
        self.assertAlmostEqual(np.log(price(self.b,0.,0)["value"])/ETA,pure["private"])
        self.assertAlmostEqual(np.log(price(self.b,0.)["value"])/ETA,pure["shared"])
        self.assertAlmostEqual(price(self.b,1.)["traffic"],0.)
        no_signal=stops(self.p,self.t,[.5])
        self.assertAlmostEqual(price(no_signal,0.,0)["value"],price(no_signal,0.)["value"])
        self.assertEqual(price(no_signal,.0001)["traffic"],0.)

    def test_independent_primitive_enumeration(self):
        # Directly sum 4^4 binary local worlds with one root, without using kernel matrices.
        path=price(self.b,.02)
        self.assertEqual(START[path["start"]].size,4)
        bits=np.array(list(product(range(16),repeat=4)))
        first=START[path["start"]]
        obs=BITS[bits,np.arange(4)*0+first]
        table=record(path)
        f=lambda c,t,h:table.get(h,-1)
        count=np.empty(16)
        actions=np.empty((16,4),int)
        for j,y in enumerate(BITS.tolist()):
            a,h,r=dispatch(f,0,0,lambda k,i:y[k])
            count[j]=LEVEL[h]
            actions[j]=[pair[b] for pair,b in zip(r,y)]
        idx=obs@[8,4,2,1]
        loss=np.zeros(len(bits))
        for j,a in enumerate(first):
            act=actions[idx,j]
            assert (act!=a).all()
            for b in range(4):
                if a!=b:
                    tid,=np.flatnonzero((TREES==[a,b,b]).all(1))
                    loss+=np.where(act==b,self.t[tid,bits[:,j]],0.)/4
        prob=np.zeros(len(bits))
        for h in range(16):
            d=np.count_nonzero(BITS[bits]!=BITS[h],axis=(1,2))
            prob+=self.p[h]*(.02**d)*(.98**(16-d))
        self.assertAlmostEqual(prob.sum(),1.)
        self.assertAlmostEqual(prob@np.exp(ETA*(loss+.02*count[idx])),path["value"])
        self.assertAlmostEqual(prob@count[idx],path["traffic"])

    def test_immutable_noise(self):
        x=stops(self.p,self.t,[.02,.35],[.4,.6])
        plan=price(x,.008)
        vals=[replay(self.p,self.t,e,plan,.008)[0] for e in (.02,.35)]
        self.assertAlmostEqual(plan["value"],np.dot(vals,[.4,.6]))
        self.assertLessEqual(plan["value"],plan["static"]+1.e-12)

    def test_budget(self):
        for q in (0.,.5,1.,1.7,2.,4.):
            plan=envelope(self.b,q)
            check_mixture(self.p,self.t,.02,plan)
            self.assertLessEqual(plan["rate"],q+1e-10)
            self.assertLessEqual(plan["ce"],envelope(self.b,q,True)["ce"]+1e-10)
            self.assertLess(plan["gap"],1e-10)

    def test_invalid(self):
        for x in (-1.,.51):
            self.assertRaises(ValueError,stops,self.p,self.t,[x])
        for f in (lambda *_:0,lambda *_:-1):
            self.assertRaises(ValueError,dispatch,f,1,1,lambda *_:0)
        self.assertRaises(ValueError,dispatch,lambda *_:0,0,0,lambda *_:True)

if __name__=="__main__":
    unittest.main()
