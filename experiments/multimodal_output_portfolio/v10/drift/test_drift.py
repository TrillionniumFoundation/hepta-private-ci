"""Small, offline checks. No media, cloud or host dependencies."""
import unittest
from decimal import Decimal,localcontext
from bounds import F,D,LEVEL,samples,exponential,tangent_prices,scales
from residual import c,np,m,Path,json,sample,rounding,scale,center,score_batch,fit_bank
from frontier import coefficients,prices,stressed,solution,FACTORS,NUM
from scipy.optimize import minimize

HERE=Path(__file__).resolve().parent


def fake(count,seed=122):
    rng=np.random.default_rng(seed)
    return np.arange(count),rng.uniform(size=(count,422)),[np.broadcast_to(np.eye(4),(count,4,4))]+[
        rng.integers(256,size=(count,4,t))/255 for t in (960,100,600)],0


class DriftTests(unittest.TestCase):
    def test_exp_bound(self):
        with localcontext() as ctx:
            ctx.prec=80
            for i in [0,1,3,12,729,10**5,10**9,10**40]:
                t=F(i,13)
                lo,hi=exponential(t)
                actual=(-Decimal(i)/13).exp()*D
                self.assertLessEqual(lo,actual)
                self.assertLessEqual(actual,hi)
                self.assertLessEqual(hi-lo,2)

    def test_full_integer_bound(self):
        train=fake(18)
        a,x,y,_=fake(2,641)
        p,w=c.generate(train,[x])
        h,r=c.evaluate(p,y,w)
        for i in range(2):
            coef=samples([g[i] for g in p],[v[i] for v in y],scales(train[2]))
            price=tangent_prices(coef)
            self.assertGreater(c.SHARED@h[i]@c.SHARED,float(price)-1.e-12)
            v=c.INDEP
            true=2*h[i]@v-v@h[i]@v
            gap=true-np.asarray(coef)/D
            self.assertGreaterEqual(float(gap.min()),-1.e-12)
            self.assertLess(float(gap.max()),1.e-8)
            self.assertLessEqual(float(price),np.mean(coef)/D+1.e-11)

    def test_robust_weights(self):
        rng=np.random.default_rng(421)
        for n in (3,6,16):
            for rho in (0.,.2,.9,1.6,3.):
                z=rng.normal(size=n)
                if n==6:z[1:]=0.
                p=prices(z,rho)
                self.assertAlmostEqual(p.sum(),1)
                self.assertLessEqual(n*p@p,1.+rho**2+1.e-10)
                if not rho:continue
                ref=minimize(lambda x:-x@z,np.full(n,1./n),method="SLSQP",bounds=[(0,1)]*n,
                    constraints=[dict(type="eq",fun=lambda x:1-x.sum()),
                                 dict(type="ineq",fun=lambda x:1.+rho**2-n*x@x)],
                    options=dict(ftol=1.e-11,maxiter=500))
                self.assertAlmostEqual(p@z,-ref.fun,places=6)

    def test_value_derivative(self):
        rng=np.random.default_rng(413)
        out=rng.random((16,7,3))
        gram=out@out.transpose(0,2,1)
        u=rng.dirichlet(np.ones(7))
        d=rng.normal(size=7)
        _,g,_=stressed(gram,u,.37)
        est=(stressed(gram,u+d*1.e-6,.37)[0]-stressed(gram,u-d*1.e-6,.37)[0])/2.e-6
        self.assertAlmostEqual(g@d,est,places=7)

    def test_mixture_and_prefix(self):
        tr=fake(19)
        te=fake(1,437)
        spec=(None,'mean',.35,False)
        bank=fit_bank(tr,spec)
        mu=center(tr,te[1],spec)
        expected,_=c.generate(tr,[te[1]])
        control=rounding(center(tr,te[1],(2.,'last',0.,True)))
        for left,right in zip(expected,control,strict=True):
            np.testing.assert_array_equal(left,right)
        w=scale(tr)
        for amp in [(0.,0.,0.),(.625,.375,.375)]:
            sliced=[z[:3] for z in bank]
            h,r,_,_=coefficients([q[0] for q in mu],[q[0] for q in te[2]],sliced,w,amps=[amp])
            combined=sample(mu,sliced,amp)
            direct=score_batch(combined,te[2],w)[0]
            self.assertAlmostEqual(h.mean(),direct[0])
            self.assertAlmostEqual(r.mean(),direct[1])
        out=sample(mu,bank,amp)
        for v in te[2][1:]:v.fill(1.)
        repeat=sample(center(tr,te[1],spec),bank,amp)
        for left,right in zip(out,repeat,strict=True):
            np.testing.assert_array_equal(left,right)

    def test_saved_bounds(self):
        out=json.loads((HERE/"bounds_results.json").read_text())
        for k in ("reference","two_phrases"):
            row=out[k]
            self.assertGreater(F(row["lower_adaptive"]),LEVEL)
            self.assertGreater(F(row["lower_common"]),LEVEL)
        solutions=json.loads((HERE/"frozen.json").read_text())
        for key,v in solutions['plans'].items():
            self.assertLessEqual(v['cost'],v['limit'])
            self.assertLess(v['gap'],1.e-7)
            self.assertAlmostEqual(v['gap'],v['objective']-v['lower'])
            w=np.asarray(v['weights'])
            self.assertGreaterEqual(w.min(),0)
            np.testing.assert_allclose(w.reshape(4,NUM).sum(1),.25,atol=1.e-12,rtol=0)
        self.assertGreater(solutions["plans"]["protect_ce_1.645"]["lower"],float(LEVEL))


class ExecutionTests(unittest.TestCase):
    def test_linear_oracle(self):
        from capped import vertices,A,B,C,D,NC
        rng=np.random.default_rng(75284)
        for _ in range(20):
            t=rng.normal(size=NC)
            w=vertices(t)
            ref=c.linprog(t,A_eq=A,b_eq=B,A_ub=C,b_ub=D,bounds=(0,None))
            self.assertTrue(ref.success)
            self.assertAlmostEqual(w@t,ref.fun,places=9)
            np.testing.assert_array_equal(A@w,B)
            self.assertLessEqual(float(np.max(C@w-D)),0.)

    def test_exact_row_intervals(self):
        from capped import build
        from tail import bounds,envelope,T
        from single import fit,inference,NC,active,counts
        train=fake(20)
        bag=fake(1,776)
        model=fit(train)
        actions=[inference(model,bag[1][0],i) for i in range(NC)]
        array=[np.asarray(v) for v in zip(*actions)]
        lo,hi=bounds(array,[v[0] for v in bag[2]],scales(train[2]))
        from tail import M
        gram=build(train,bag,active()["spec"])[1][0]
        self.assertTrue(np.all((lo/M<=gram)&(gram<=hi/M)))
        p=np.array(counts(16,active()))
        value=float(p@gram@p)/(T*T)
        for kind in ("capped","uniform","free"):
            lb,ub=envelope(lo,hi,p,kind)
            self.assertLessEqual(float(lb),value+1.e-12)
            self.assertLessEqual(lb,ub)
        for atom in (-1,NC,0.5):
            with self.assertRaises(ValueError):
                inference(model,bag[1][0],atom)

    def test_generated_draws(self):
        from capped import A,B,C,D
        from draw import counts,source,active,decode
        receipt=json.loads((HERE/'draw_results.json').read_text())
        for bits in (8,16):
            n=1<<bits
            p=np.asarray(counts(bits,active()))
            self.assertEqual(m.sha(source(bits)),receipt[str(bits)]['source_sha256'])
            self.assertEqual(source(bits),(HERE/f'drift_draw{bits}.hia').read_bytes())
            np.testing.assert_array_equal(A@p,n*B)
            self.assertLessEqual((C@p-n*D).max(),0.)
            self.assertEqual(receipt[str(bits)]['machine'],n+4)
            for t in (-1,n):
                with self.assertRaises(ValueError):decode(bits,active(),t)

    def test_saved_single(self):
        single=json.loads((HERE/'single_results.json').read_text())
        tails=json.loads((HERE/'tail_results.json').read_text())
        self.assertEqual(single["realizations"],(31+54+133)*196)
        for group in ('reference','two_phrases'):
            low,high=tails[group]["deployed"]["interval"]
            self.assertLess(high,float(LEVEL))
            self.assertTrue(low<=single[group]["16"]["mean"][0]<=high)
            self.assertEqual(single[group]["different"],[0,0,0])
            self.assertEqual(single[group]["16"]["above"],tails[group]["deployed"]["requests"]["impossible"])
            counts=[]
            for method in ("deployed","capped","uniform","free"):
                row=tails[group][method]["requests"]
                self.assertEqual(row["undecided"],0)
                counts.append(row["impossible"])
            self.assertEqual(counts,sorted(counts,reverse=True))


if __name__=="__main__":
    unittest.main()
