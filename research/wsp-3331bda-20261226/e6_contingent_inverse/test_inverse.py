"""Behavior, arithmetic, proof mutation, coverage, and rollback checks."""
import unittest
from copy import deepcopy
from decimal import Decimal,localcontext
from inverse import (instance,record,F,tag,serial,HERE,encoded,CLEAN,MODEL,check,BASE,
                     CTX,sha256,RADIUS,np,json,sys)
from guard import payload,unpack,verify,tanh_half,dyadic,dot,transfer,TOL
from sparse import Graph,W,HEAD,D,FEE,GAP
from splice import exchange,measure,repair
from robustness import robustness
from separator import Pair,T,tangent
from expanded import Larger,TEST
from joint import Game,retime,direct_bound,WIDE
from arms import ARMS
from plan import version

class Inverse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p,cls.old,cls.batch,cls.value=instance()
        cls.t=cls.batch[9][1]
        cls.g=Graph(cls.p,cls.t)

    def test_parent(self):
        self.assertEqual(encoded(MODEL),CLEAN)
        self.assertEqual(tag(serial(self.batch)),
            '5f035ad093f1480a685bbd5feec4a24d02fc550b1b247ee98fb2e0bd942a14d1')

    def test_hidden(self):
        p,t=self.p,self.t
        q=BASE.predict(p,CTX.initial(p))
        h=np.r_[np.tanh(BASE.network['w1']@self.g.x[0,:85]+BASE.network['b1']),1.]
        rows=[dyadic(v) for v in W[D:].reshape(4,49)]
        self.assertLess(transfer(rows,h,q['q']),float(TOL))
        for j in range(6):
            fake=q['q'].copy()
            fake[j]+=2.**-14
            with self.assertRaisesRegex(ValueError,'transfer'):
                transfer(rows,h,fake)
        row=np.array([-1.e100,np.nextafter(0.,1.),.5,1.e100])
        self.assertEqual(dot(dyadic(row),dyadic(row)),sum(F(x)**2 for x in row))

    def test_exp(self):
        with localcontext() as ctx:
            ctx.prec=90
            for j in (0,1,2,17,31,127,256,511,1024,1536):
                x=F(j,128)
                a=(Decimal(j)/128).exp()
                value=F((a-1)/(a+1))
                for lo,hi in [T(x),tanh_half(x)]:
                    self.assertLessEqual(lo,value)
                    self.assertLessEqual(value,hi)
                    self.assertLess(float(hi-lo),1.e-10)
                u,v=tangent(x)
                for k in (F(0),x,F(12)):
                    t=(Decimal(k.numerator)/k.denominator).exp()
                    self.assertGreaterEqual(u*k+v,F((t-1)/(t+1)))
                lo,hi=tanh_half(-x)
                self.assertLessEqual(lo,-value)
                self.assertLessEqual(-value,hi)
        with self.assertRaises(ValueError):
            tanh_half(F(-13))

    def test_separation(self):
        s=Pair(self.p,self.batch[8][1],self.t)
        proof=json.loads((HERE/'separation.json').read_text())
        self.assertGreater(s.audit(proof),F(43,100))
        for bad in (proof[1:],proof[:-1],proof+proof):
            with self.assertRaises(AssertionError):
                s.audit(bad)
        broken=deepcopy(proof)
        broken[0][-1]=[]
        with self.assertRaises(AssertionError):
            s.audit(broken)
        self.assertEqual(robustness(),json.loads((HERE/'corollary.json').read_text())['proof'])

    def test_expanded(self):
        s=Larger(self.p,self.batch[8][1],self.t)
        proof=json.loads((HERE/'expanded.json').read_text())
        self.assertEqual(len(proof),20)
        self.assertGreater(s.audit(proof),TEST**2)
        with self.assertRaises(AssertionError):
            s.audit(json.loads((HERE/'separation.json').read_text()))

    def test_actor(self):
        for i in (8,9):
            t=self.batch[i][1]
            d=Graph(self.p,t).local(True)[0]
            passed,info=verify(self.p,t,d)
            self.assertTrue(passed)
            self.assertEqual(info['first'],1)
            self.assertGreaterEqual(info['gap'],GAP)
            self.assertLessEqual(info['n'],196)
            d[FEE]=0.
            self.assertFalse(verify(self.p,t,d)[0])
        self.assertEqual(encoded(MODEL),CLEAN)

    def test_caps(self):
        p,t=self.p,self.t
        d=self.g.local(True)[0]
        data=payload(p,t,d)
        for bad in (data[:-1],data+b'!',data[:102]+data[102:][::-1]):
            with self.assertRaises(ValueError):
                unpack(p,t,bad,sha256(data).digest())
        with self.assertRaisesRegex(ValueError,'binding'):
            unpack(dict(p,id='new'),t,data,sha256(data).digest())
        with self.assertRaisesRegex(ValueError,'binding'):
            unpack(p,self.batch[8][1],data,sha256(data).digest())
        d=np.zeros_like(W)
        d[FEE]=.625
        self.assertEqual(verify(p,t,d)[1]['reason'],'replay')
        d[FEE]=np.nextafter(.625,1.)
        self.assertEqual(verify(p,t,d)[1]['reason'],'radius')
        d[:197]=.001
        self.assertEqual(verify(p,t,d)[1]['reason'],'word budget')
        d[FEE]=np.nan
        self.assertEqual(verify(p,t,d)[1]['reason'],'numbers')

    def test_recompose(self):
        valid={t:(i not in (5,6)) for i,(_,t) in enumerate(self.batch)}
        def try_new(t):
            g=Graph(self.p,t)
            x=g.local(False)[0]
            return verify(self.p,t,x)[0] or verify(self.p,t,g.fixed(x)[0])[0]
        new,pairs=repair(self.p,self.batch,valid.copy(),try_new)
        self.assertEqual(len(new),len(self.batch))
        self.assertEqual(len(pairs),2)
        self.assertEqual(measure(new),measure(self.batch))
        self.assertNotEqual(new,self.batch)
        b=direct_bound(Game(self.p,retime(self.p,self.old)),self.old,new,WIDE)
        self.assertEqual(b,self.value)
        self.assertIsNone(repair(self.p,self.batch,valid.copy(),lambda t:False)[0])
        self.assertIsNone(repair(self.p,self.batch,{t:False for t in valid},try_new)[0])
        self.assertEqual(encoded(MODEL),CLEAN)

    def test_grad(self):
        rng=np.random.default_rng(71)
        g=self.g
        x=rng.normal(size=len(W))*.001
        v=rng.normal(size=len(W))
        v/=np.linalg.norm(v)
        f=lambda z:g.loss(z,.001,.01)
        h=1.e-5
        self.assertAlmostEqual(float(f(x)[1]@v),(f(x+h*v)[0]-f(x-h*v)[0])/(2*h),places=8)
        self.assertLess(np.max(abs(g.gradient(x)[1]@v-
                         (g.margins(x+h*v)[0]-g.margins(x-h*v)[0])/(2*h))),1.e-8)

    def test_results(self):
        env=record('freeze.json',version(),'verify')
        lock=json.loads((HERE/'plans.json').read_text())
        self.assertEqual(env,lock['freeze'])
        self.assertEqual(set(lock['studies']),{'old','near','iid','stress'})
        for panel,item in lock['studies'].items():
            x=json.loads((HERE/f'metrics_{panel}.json').read_text())
            self.assertEqual(x['plans'],tag(lock))
            cpu=json.loads((HERE/f'cpu_{panel}.json').read_text())
            self.assertEqual(tag(cpu),item['meter'])
            self.assertEqual(item['n'],len(cpu['ns']))
            for law,scores in x['score'].items():
                for k in ARMS:
                    for mode in ('clean','wide'):
                        self.assertEqual(scores[mode][k]['losses'],0)
                        self.assertGreaterEqual(scores[mode][k]['dJ'],item['lower'][k]-1.e-10)
if __name__=='__main__':
    unittest.main()
