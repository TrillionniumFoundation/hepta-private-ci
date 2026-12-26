"""No corpus access. Check analytic moments, packet semantics and clean parity."""
import itertools
import unittest
from models import arc,np,MODES,threadpool_limits
import stress as s
from transport import packet, receive
import blind
import shrink


class StressTests(unittest.TestCase):
    def test_sensor_moments(self):
        # Independent exact quadrature. Each one-sided interpolation is affine
        # in the shift so two nodes per side integrate the second moment.
        x=np.random.default_rng(118).normal(size=(80,4,2)) + np.arange(4)[None,:,None]
        sensor=s.Sensor(x)
        r,sigma=.48,.3
        points=[sgn*r*(1+u/np.sqrt(3))/2 for sgn in [-1,1] for u in [-1,1]]
        m,xy,yy=sensor.law(r,sigma)
        operators=[]
        for a,b in itertools.product(points,repeat=2):
            A=np.eye(4)
            for t,z in ((1,a),(2,b)):
                A[t,t]-=abs(z)
                A[t,t+(1 if z>0 else -1)] += abs(z)
            operators.append(np.kron(A,np.eye(2)))
        first = np.mean(operators,axis=0)
        second = sensor.c + np.outer(sensor.mu,sensor.mu)
        cov = np.mean([A@second@A.T for A in operators],axis=0)-np.outer(m,m)+sigma**2*np.eye(len(m))
        np.testing.assert_allclose(m,first@sensor.mu,atol=1e-12)
        np.testing.assert_allclose(xy,sensor.c@first.T,atol=1e-12)
        np.testing.assert_allclose(yy,cov,atol=1e-12)

    def test_no_erasure_information(self):
        x=np.random.default_rng(8).normal(size=(70,8,6))
        sensor=s.Sensor(x[:50])
        for case in ("drop2","joint"):
            a,i=s.corruption(x[50:],case,"digits",3)
            reference=sensor.restore(a,i,s.CASES[case])
            if case=="drop2":
                seen=np.ones_like(a,dtype=bool)
                for offset in range(2):
                    seen[np.arange(20),i+offset]=False
                np.testing.assert_allclose(reference[seen],a[seen],atol=1e-10)
            for off in range(s.CASES[case][0]):
                a[np.arange(20),i+off]=1e5
            np.testing.assert_array_equal(reference,sensor.restore(a,i,s.CASES[case]))

    def test_blind_mask_and_causal_prefix(self):
        rng=np.random.default_rng(844)
        train=rng.normal(size=(96,6,4))
        x=rng.normal(size=(15,6,4))
        method=blind.Blind(train)
        starts=rng.integers(0,6,size=len(x))
        ref=method.predict(x,starts,1)
        y=x.copy()
        y[np.arange(len(x)),starts]=1e5
        np.testing.assert_array_equal(ref,method.predict(y,starts,1))
        changed=x.copy()
        changed[:,3:]=1e4
        for kind in ("causal","frame","diagonal"):
            np.testing.assert_allclose(shrink.apply(x,method.sensor,kind)[:,:3],
                                       shrink.apply(changed,method.sensor,kind)[:,:3],atol=1e-12)
        projector=shrink.projector(method.sensor,"full")
        scale=shrink.projector(method.sensor,"amplitude")
        c=method.sensor.c
        self.assertAlmostEqual(np.trace(projector.T@c@projector),np.trace(scale.T@c@scale))

    def test_codec_roundtrip(self):
        rng=np.random.default_rng(1)
        for t in (6,8):
            b=arc.B0+arc.DB*rng.uniform(-1.,1.,(17,t,16))
            for bits in s.BITS:
                for alpha in (0.,.6,1.):
                    q=s.levels(bits)
                    buf=packet(b,q,alpha)
                    self.assertEqual(buf.shape,(17,t*16*bits//8))
                    received=receive(buf,q,t,16)
                    np.testing.assert_array_equal(received,s.codec(b,q,alpha))
                    np.testing.assert_array_equal(buf[:3],packet(b[:3],q,alpha))
                    with self.assertRaises(ValueError):
                        receive(buf[:,1:],q,t,16)

    def test_error_feedback(self):
        values=np.random.default_rng(911).uniform(-.45,.45,(15,100,4))
        b=arc.B0+arc.DB*values
        q=s.levels(2)
        received=(s.codec(b,q,1.)-arc.B0)/arc.DB
        # With no overload, the prefix sum equals the residual, bounded by half a bin.
        self.assertLess(np.abs((values-received).cumsum(1)).max(),.2500000001)

    def test_physical_boundary_and_no_bypass(self):
        rng=np.random.default_rng(333)
        p=arc.init("dual",13)
        for mode in MODES:
            for domain,d,t in (("audio",16,6),("digits",8,8)):
                x=rng.normal(size=(24,t,d))
                b=s.channels(x,p,mode,domain)
                self.assertTrue((arc.hi.B<=b).all() and (b<=arc.lo.B).all())
                np.testing.assert_allclose(s.upper(b,p,mode),arc.network(p,domain,x,mode)[0],atol=1e-11)
                mute=s.upper(np.full_like(b,arc.B0),p,mode)
                self.assertLess(np.ptp(mute,axis=0).max(),1e-12)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        unittest.main()
