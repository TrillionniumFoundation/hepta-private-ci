import tempfile,unittest,math
from fractions import Fraction
import numpy as np
from .native import Signed,load,states,weights,decode,D,B,Q,N,identity,PUBLIC,read
from .dual import coordinates,draw
from .joint import gram,factor


class TestSigned(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s=load()
        cls.a,cls.b=cls.s["rows"][0],cls.s["rows"][-1]
        cls.tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.h=Signed(cls.tmp.name)

    def test_service(self):
        r=read(PUBLIC/"SERVICE.json")
        self.assertEqual(r["workload"],identity(PUBLIC/"WORKLOAD.json"))
        self.assertEqual(r["native"],self.h.write_info["artifact_sha256"])
        self.assertEqual(r["program"],self.h.write_info["core_sha256"])
        self.assertTrue(all(c["status"]=="proved" for c in r["checks"]))
        self.assertFalse(r["adopted"])

    def test_reverse(self):
        draft=self.h.transition(self.a,self.b)
        self.assertEqual(self.h.transition(draft,self.a),tuple(self.a))
        self.assertRaises(ValueError,self.h.transition,draft,[Q-N+1]+[1]*(N-1))
        self.assertEqual(draft,tuple(self.b))

    def test_overflow(self):
        self.assertRaises(ValueError,states,[0]*(N-1)+[D+1])
        self.assertRaises(ValueError,states,[0]*(N-1)+[-D-1])
        self.assertRaises(ValueError,states,[False]*N)

    def test_rounded(self):
        for sign in (-1,1):
            for k in (B-2,B-1,B,B+1,D-1):
                h=[sign*k]*N
                h[0]+=sign
                q=[Q//2,Q//2-N+2]+[1]*(N-2)
                self.assertEqual(self.h.read(q,h)[1],round(Fraction(sign*(2*k+1),2)))

    def test_no_publication(self):
        for v in (0,Q+1,D-1):
            self.assertEqual(self.h.raw(weights(self.a[:-1]+[v]),states([1]*N)),(2,None))
        self.assertEqual(self.h.raw(weights(self.b),states([0]*N),40),(1,None))
        self.assertEqual(self.h.raw(weights([Q]*N),states([0]*N)),(3,None))

    def test_trap_readback(self):
        self.assertRaises(ValueError,decode,b"\xff"*48)

    def test_known_law(self):
        self.assertAlmostEqual(gram([1,2],1.)[0,1],(1-math.exp(-3))/3)
        with self.assertRaises(ValueError):
            factor([float("inf")],1.,1e-13)

    def test_endpoints(self):
        r=self.s["rates"]
        for t in (self.s["deltas"][0],self.s["deltas"][-1]):
            f,*_=coordinates(r,t)
            cov=gram(r,t)
            sd=np.sqrt(cov.diagonal())
            self.assertLess(np.max(abs(f[:N]@f[:N].T-cov)/np.outer(sd,sd)),1e-10)
            g=np.random.default_rng(991)
            x,y,_=draw(f,g,16,.1/sd[0])
            np.testing.assert_allclose(x[:,[0]]+y,x,atol=1e-13,rtol=0)

    def test_invalid_dt(self):
        for t in (0,-1,float('nan'),float('inf')):
            self.assertRaises(ValueError,coordinates,self.s["rates"],t)

    def test_inputs(self):
        self.assertRaises(ValueError,coordinates,self.s["rates"][::-1],1.)
        lock=read(PUBLIC/"DUAL.json")
        self.assertEqual(lock["extra_digest"],identity(PUBLIC/"REF48.json"))
        self.assertTrue(lock["all"]["pass"])


if __name__=="__main__":
    unittest.main()
