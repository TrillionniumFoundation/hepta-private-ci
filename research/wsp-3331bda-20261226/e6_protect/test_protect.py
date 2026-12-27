import unittest
from decimal import Decimal,localcontext
from fractions import Fraction as F
import pairs as e
from pairs import np
import fit
import margin
import evaluate as ev
import audit

class Certificates(unittest.TestCase):
    def test_exact_rank_and_refusal(self):
        c=np.array([[1.,1.],[1.,1.+2.**-50]])
        x=np.array([[1.,0.],[1.,1.]])
        w=np.eye(2)
        self.assertEqual(e.geometry(c,x,w)['rank'],2)
        with self.assertRaises(ValueError):
            e.geometry(c,c,w)
        with self.assertRaises(ValueError):
            e.geometry(np.ones_like(c),x,w)

    def test_dual(self):
        # One-dimensional exact optimum for squared residuals (1-2d)^2+d^2.
        c=np.ones((1,1))
        r=fit.bound(c,c*2,-c)
        self.assertTrue(0.199999<r['fraction']<=.2)
        self.assertLessEqual(r['fraction_floor'],20000000)

    def test_integer_tanh(self):
        with localcontext() as ctx:
            ctx.prec=100
            for i in [-6400,-170,-1,0,1,2,800,6399,6400]:
                l,u=margin.interval(i,100)
                y=(Decimal(i)/50).exp()
                val=(y-1)/(y+1)*margin.S
                self.assertTrue(l<=val<=u)
                self.assertLess((u-l)/margin.S,1.e-10)
            with self.assertRaises(ValueError):
                margin.interval(65,1)

    def test_delta_cap(self):
        with self.assertRaises(ValueError):
            fit.archive(np.ones((48,1))*10,[43])
        with self.assertRaises(ValueError):
            fit.archive(np.full((48,1),np.nan),[44])
        self.assertEqual(e.sha(e.FILE.read_bytes()),e.PIN)

class Interface(unittest.TestCase):
    def setUp(self):
        self.p=e.worlds.sample(e.TRAIN,1,'small')[0]
        self.p['read_delay'][0]=2
        self.p['failure_probability']=.25
        self.p['reliability'][:2]=[.6,.9]
        self.p['drive'][:2]=[-1,1]
        self.s=e.CTX.initial(self.p)

    def test_history(self):
        p=self.p
        with self.assertRaises(ValueError):
            e.child(p,self.s,2,0)
        before=e.child(p,self.s,2,None)
        ok=e.child(p,before,1,1)
        fail=e.child(p,before,1,-1)
        for s,flag in zip((self.s,before,ok,fail),(False,False,True,False),strict=True):
            x=e.view(e.BASE,p,s)
            z,observed,aux=e.distort('clock',p,s,x,True)
            self.assertEqual(flag,observed)
            if flag:
                self.assertEqual(aux['history'][0]['observation_tick'],1)
                self.assertEqual(aux['last_reliability'],.6)
                self.assertEqual(s['last_reliability'],.9)
            np.testing.assert_array_equal(e.recover('clock',p,s,z,observed,aux),x)
        self.assertFalse(e.CTX.legal(p,fail)[2])
        self.assertTrue(e.CTX.legal(p,fail)[3])

    def test_bank_guard_and_table(self):
        p,s=self.p,self.s
        x=e.view(e.BASE,p,s)
        z,f,aux=e.distort('threshold',p,s,x,True)
        self.assertTrue(f)
        np.testing.assert_array_equal(e.recover('threshold',p,s,z,f,aux),x)
        z[76:79]=[.5,.1,.9]
        with self.assertRaises(ValueError):
            e.distort('threshold',p,s,z,False)
        self.assertEqual([e.TABLES[a][3] for a in (False,True)],[0,8])
        for active in [False,True]:
            z,f,aux=e.distort('drive',p,s,x,active)
            self.assertEqual(f,active)
            np.testing.assert_array_equal(e.recover('drive',p,s,z,f,aux),x)

    def test_bill(self):
        p=self.p
        t=ev.Plans(p,{})
        actions={t.root:2}
        pending,=t.children(t.root,2)
        actions[pending]=1
        failure,zero,one=t.children(pending,1)
        actions.update({failure:3,zero:4,one:5})
        stop,=t.children(failure,3)
        actions[stop]=0
        for law in ev.load_scoring():
            dist,sums=ev.payoff(t,e.CTX.Oracle(p,law,e.MODEL['confusion']),actions.items())
            ev.compact(dist,sums,True)
            calls,fees,hit,read,repair,submit=sums
            self.assertEqual((calls,read,submit),(3+repair,1,1-repair))
            # The binary64 transition vector is normalized after conversion
            # to rational values, so its failure entry can differ by ~1 ulp.
            self.assertLess(abs(repair-F(1,4)),F(1,10**12))
            price=p['read_price'][0]+p['latency_price']*sum(p['duration'][:2])
            extra=p['repair_price']+p['latency_price']*p['duration'][2]
            self.assertAlmostEqual(float(fees),price+.25*extra)
            self.assertEqual(sum(dist.values()),1)

    def test_tie_and_mask(self):
        self.assertEqual(e.action(np.zeros(6),[True]*6),0)
        self.assertEqual(e.action(np.array([1,2,3,4,5,6]),[True,True,False,False,False,False]),1)
        with self.assertRaises(ValueError):
            e.action(np.zeros(6),[False]*6)

    def test_pooled_tail(self):
        # 2.5% loss -1 in the whole pool, then 2.5% gain 1. Tail loss is 0.
        a=({-800:.05,800:.95},[2.,0,0,0,0,0])
        b=({800:1.},[1.,0,0,0,0,0])
        result=ev.pool([a,b],np.array([[.5,.5],[1.,0.]]))
        np.testing.assert_allclose(result[:,:4],[[.935,.95,0.,1.5],[.63,.9,1.,2.]],atol=1.e-12)

class Fit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=e.collect()

    def test_reverse_mode(self):
        rng=np.random.default_rng(88)
        for tag in e.SLICES:
            f=fit.distiller(self.d,tag)
            x=rng.normal(size=48*len(e.SLICES[tag]))*.01
            g=f(x)[1]
            for i in range(3):
                v=rng.normal(size=x.shape)
                v/=np.linalg.norm(v)
                h=1.e-5
                self.assertAlmostEqual((f(x+h*v)[0]-f(x-h*v)[0])/(2*h),float(g@v),places=8)

    def test_solvers_and_safety(self):
        for tag in e.SLICES:
            c,x,w,j=fit.selected(self.d,tag)
            soft=fit.protected_delta(w,x,c,precision='reference')
            bp,report=fit.gradient(c,x,w)
            self.assertLess(np.linalg.norm(bp-soft),1.e-8)
            alpha,_=fit.margins(self.d,c,soft)
            p=e.NET['w1'].copy()
            p[:,j]+=alpha*soft
            self.assertGreater(margin.strict(self.d,j,p),0)
            if tag=='threshold':
                p[:,j]=w[:,e.ORDER]
                with self.assertRaises(ValueError):
                    margin.strict(self.d,j,p)

class Evidence(unittest.TestCase):
    def test_envelope(self):
        a=audit.Acc()
        dist={F(-3,2):F(1,29),F(1,2):F(28,29)}
        calls=F(7,3)
        a.add(audit.row(dist,[calls,F(1,2),F(28,29),1,0,1]))
        goal=e.worlds.summary.metrics(dist,calls,F(0))['J']
        lo,hi=a.bounds()
        self.assertLessEqual(lo,goal)
        self.assertGreaterEqual(hi,goal)
        self.assertLess(hi-lo,F(1,10**12))

    def test_posthoc(self):
        out=e.json.loads((e.HERE/'audit.json').read_bytes())
        self.assertEqual(out['results'],e.sha((e.HERE/'results.json').read_bytes()))
        self.assertEqual(out['program'],e.sha((e.HERE/'audit.py').read_bytes()))
        for method,n in out['plans_differ_vs_soft'].items():
            if method.endswith('/gradient'):
                self.assertEqual(n,0)
        old=out['J_pico']['drive/fault/zero']
        new=out['J_pico']['drive/fault/adapter']
        self.assertGreater(new[0][0],old[0][1])
        self.assertLess(new[1][1],old[1][0])

    def test_chain(self):
        raw=(e.HERE/'seal.json').read_bytes()
        seal=e.json.loads(raw)
        out=e.json.loads((e.HERE/'results.json').read_bytes())
        self.assertEqual(e.sha(raw),out['seal'])
        self.assertEqual(seal['source'],e.sha(e.PINS.read_bytes()))
        for path,digest in seal['files'].items():
            self.assertEqual(digest,e.sha((e.HERE/path).read_bytes()))
        self.assertEqual(out['n'],512)
        self.assertEqual(out['blocks'],16)
        self.assertEqual(len(out['rows']),len(list(ev.arms())))
        for tag,mode,method in ev.arms():
            rec=out['rows']['/'.join((tag,mode,method))]
            if method=='adapter':
                self.assertEqual(rec['diagnostics'][:5],[0]*5)
                for law in ev.LAWS:
                    self.assertEqual(rec[law+'_vs_clean'],[0]*3)
            if method=='zero':
                for law in ev.LAWS:
                    self.assertEqual(rec[law+'_vs_zero'],[0]*3)
            for law in ev.LAWS:
                j,r,c,n,fee,hit,read,repair,submit=rec[law]
                self.assertAlmostEqual(j,r-.25*c-.01*n,places=11)
                self.assertAlmostEqual(r,2*hit-submit-fee,places=11)
                self.assertTrue(1<=n<=7 and 0<=read<=3)

if __name__=='__main__':
    unittest.main()
