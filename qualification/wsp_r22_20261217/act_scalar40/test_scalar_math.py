"""Independent scalar-contract cases; no saved states/model/quality evaluation."""
import math,unittest
import scalar_math as s

class ScalarContract(unittest.TestCase):
 def test_known_log_odds_optimum_and_budgets(self):
  a=[0.]*4;b=[1.]*4;y=[True,True,True,False]
  d=s.direct(a,b,y,5.,0.);g=s.projected_gradient(a,b,y,5.,0.)
  self.assertAlmostEqual(d["t"],math.log(3),places=14)
  self.assertAlmostEqual(g["t"],math.log(3),places=12)
  self.assertEqual(d["derivative_evaluations"],80);self.assertEqual(g["updates"],80)
 def test_boundary_with_known_monotone_loss(self):
  for label,expected in ((True,.2),(False,-.2)):
   d=s.direct([0.],[2.],[label],.2,0.)
   self.assertEqual(d["t"],expected);self.assertEqual(d["derivative_evaluations"],2)
 def test_flat_and_singleton_preserve_projected_start(self):
  for r,initial,expected in ((3.,7.,3.),(0.,7.,0.)):
   d=s.direct([10.,-5.],[0.,0.],[True,False],r,initial)
   g=s.projected_gradient([10.,-5.],[0.,0.],[True,False],r,initial)
   self.assertEqual(d["t"],expected);self.assertEqual(g["t"],expected)
   self.assertEqual(d["derivative_evaluations"],0);self.assertEqual(g["updates"],0)
 def test_label_feature_complement_symmetry(self):
  a=[.3,-.7,1.2];b=[2.,-.5,1.];y=[True,False,False]
  x=s.direct(a,b,y,3.,.4)
  q=s.direct([-v for v in a],[-v for v in b],[not v for v in y],3.,.4)
  self.assertEqual(x["t"],q["t"])
  self.assertAlmostEqual(s.objective(x["t"],a,b,y),
   s.objective(q["t"],[-v for v in a],[-v for v in b],[not v for v in y]),places=15)
 def test_global_curvature_and_gd_descent(self):
  a=[.3,-.7,1.2];b=[2.,-.5,1.];y=[True,False,False]
  L=s.lipschitz(b);r=.4;t=.31
  old=s.objective(t,a,b,y)
  for _ in range(80):
   gradient=s.derivative(t,a,b,y);new=s.projected(t-gradient/L,r)
   loss=s.objective(new,a,b,y)
   self.assertLessEqual(loss,old+2e-16);self.assertLessEqual(abs(new),r)
   t,old=new,loss
  g=s.projected_gradient(a,b,y,r,.31)
  self.assertEqual(t,g["t"])
  # Independent second derivative of logistic CE cannot exceed the chosen L.
  for t in (-10.,-.1,0.,.7,10.):
   curvature=.1*math.fsum(v*v*s.sigmoid(u+t*v)*s.sigmoid(-u-t*v) for u,v in zip(a,b))/len(a)
   self.assertLessEqual(curvature,L*(1+1e-15))
 def test_extremes_and_invalid_contract(self):
  self.assertEqual(s.objective(0.,[1e4],[1.],[True]),0.)
  self.assertEqual(s.objective(0.,[-1e4],[1.],[False]),0.)
  for call in (lambda:s.direct([0.],[1.],[1],1.,0.),
   lambda:s.direct([0.],[1.],[True],-1.,0.),
   lambda:s.direct([float("nan")],[1.],[True],1.,0.)):
   with self.assertRaises(ValueError):call()
if __name__=="__main__":unittest.main()
