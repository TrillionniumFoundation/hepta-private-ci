"""Independent analytic anchors for the integer certificate consumer."""
import sys,unittest,math
from pathlib import Path
from decimal import Decimal as D,localcontext
sys.path.insert(0,str(Path(__file__).resolve().parent))
from certificate import certify

class Anchors(unittest.TestCase):
    def contains(self,bounds,x):
        self.assertLessEqual(D(bounds[0]),x)
        self.assertGreaterEqual(D(bounds[1]),x)
    def test_constant(self):
        for k in [[1],[0,11,0],[3,1,7]]:
            val,p=certify(k,[7]*len(k),.25,2,.05)
            self.assertTrue(all(x==[7.,7.] for x in val.values()))
            self.assertEqual(val,certify(k,[7]*len(k),.25,2,.05,p)[0])
    def test_unobserved(self):
        # Beta(1/2,1/2) with counts (1,0) forces q0 >= alpha/(2R).
        with localcontext() as ctx:
            ctx.prec=90
            for x in [-2,2]:
                a,w=certify([1,0],[0,x],1,3,.25)
                t=D(1)/24
                edge=-(t+(1-t)*D(-x).exp()).ln()
                self.contains(a['lower'],min(edge,D(0)))
                self.contains(a['upper'],max(edge,D(0)))
    def test_seen(self):
        # k=(1,1) gives q(1-q)>=alpha/(8R).
        with localcontext() as ctx:
            ctx.prec=90
            a,_=certify([1,1],[1,3],.5,2,.25)
            r=(1-D(1)/16).sqrt()
            for name,v in [('lower',r),('upper',-r),('nominal',D(0))]:
                t=(1+v)/2
                target=D(1)-2*(t+(1-t)*D(-1).exp()).ln()
                self.contains(a[name],target)
    def test_round_trip(self):
        for a in range(6):
            for b in range(6-a):
                for y in [[0,1,2],[1,1,0]]:
                    args=([a,b,5-a-b],y,1,3,.05)
                    z,p=certify(*args)
                    self.assertEqual(z,certify(*args,p)[0])
                    self.assertLess(max(x[1]-x[0]for x in z.values()),1e-12)
    def test_guarded_profile(self):
        for k in [[0,0],[1,256]]:
            with self.assertRaises(ValueError):certify(k,[0,1],1,1,.05)
        with self.assertRaises(ValueError):certify([1,1],[0,17],1,1,.05)

if __name__=='__main__':unittest.main()
