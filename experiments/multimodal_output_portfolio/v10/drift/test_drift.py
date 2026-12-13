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


if __name__=="__main__":
    unittest.main()

