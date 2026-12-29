"""Fraction oracle for the change of basis and both integer paths."""
import unittest
import tempfile
from fractions import Fraction as F
from .single import build,consume,load,N,Q,S,Signed,np,math,read,Path

class Compact(unittest.TestCase):
    def test_domains(self):
        r=load()['rates']
        for t in (0.,-1.,math.inf,math.nan):
            with self.assertRaises(ValueError):build(r,t)
        for a in (r[:-1],[r[1]]+r[1:],list(reversed(r))):
            with self.assertRaises(ValueError):build(a,1.)

    def test_dual(self):
        rows=load()['rows']
        w=(rows[0],rows[-1])
        with tempfile.TemporaryDirectory() as td:
            hia=Signed(td)
            for slow in (1,2,73,N):
                mass=[sum(a[:slow]) for a in w]
                for a,b in ((-54,17),(30,-80),(0,0),(-30,-50)):
                    base=F(3,2)*F(2)**a
                    coefs=[F(0)]+[F((1-2*(i%2))*(i+1),128)*F(2)**b for i in range(1,N)]
                    y=np.array([float(base),*map(float,coefs[1:])])
                    raw,near,complete,_=consume(hia,y,w,mass)
                    # Build actual mode i directly, with no shared-offset calculation.
                    full=[c+(base if j<slow else F(0)) for j,c in enumerate(coefs)]
                    vals=[sum(x*v for x,v in zip(row,full))/Q for row in w]
                    self.assertEqual(float(vals[1]-vals[0]),raw)
                    self.assertEqual(float(vals[1]),complete[0])
                    step=F(2)**b/S
                    rounded=[round((v-m*base/Q)/step)*step+m*base/Q for v,m in zip(vals,mass)]
                    self.assertEqual(float(rounded[1]-rounded[0]),near)
                    self.assertEqual(float(rounded[1]),complete[1])
                self.assertEqual(consume(hia,np.zeros(N),w,mass)[:3],(0.,0.,[0.,0.]))

    def test_record(self):
        doc=Path(__file__).resolve().parents[3]/'research/hcsn_compact_joint_20261229'
        r=read(doc/'SINGLE.json')
        self.assertEqual(len(r['grid']),63)
        self.assertEqual(len(r['switches']),16)
        self.assertEqual(sum(z['n'] for z in r['grid']),21504)
        for z in r['grid']+r['switches']:
            self.assertEqual(z['factor_bytes'],8*N*z['width'])
            self.assertLessEqual(z['width'],N)
            self.assertLess(z['relative_variance'],1.e-7)
            self.assertLess(z['covariance'],1.e-10)
        for z in r['grid']:
            for key in ['raw','rounded']:
                self.assertLess(z[key]['relative_rms'],1.e-3)
                self.assertEqual(z[key]['zeros']+z[key]['sign_disagreements'],0)
        self.assertTrue(r['summary']['passed'])

if __name__=='__main__':unittest.main()
