"""Independent small guards; no real input or outcome read."""
import math,unittest
from fractions import Fraction
import numpy as np
from profile_capture import ints,exact_norms
from solve import norm_upper,profile_pass,S
class MathChecks(unittest.TestCase):
 def test_dyadics_sign_and_subnormal(self):
  a=np.array([0,0x80000000,1,0x007fffff,0x00800000,0x3f800000,0xbf800000,0x7f7fffff],dtype='<u4').view('<f4')
  for x,v in zip(a,ints(a)):self.assertEqual(Fraction(float(x)),Fraction(v,S))
 def test_full_global_and_layer_budgets(self):
  p=np.array([1.,0.],dtype='<f4');c=np.array([1.,.004],dtype='<f4');e=exact_norms(p,c)
  self.assertFalse(profile_pass({'only':e}))
  f=np.array([100.],dtype='<f4');self.assertTrue(profile_pass({'row':e,'fixed':exact_norms(f,f)}))
 def test_norm_upper_and_rational_cauchy(self):
  for x in [[1,2,3],[1<<149,3<<148],[-13,77,31],[0,0]]:
   v=norm_upper(x);n=sum(z*z for z in x)
   self.assertGreaterEqual(v*v,Fraction(n,S*S));self.assertLessEqual(v-Fraction(math.isqrt(n),S),Fraction(1,S))
  wp=list(ints(np.array([1.,.25],dtype='<f4')));d=list(ints(np.array([.4,-.5],dtype='<f4')))
  a=sum(x*y for x,y in zip(wp,d));D=sum(x*x for x in d);W=sum(x*x for x in wp);self.assertTrue(40000*a*a>W*D)
  for x in range(-20,21):
   for y in range(-20,21):
    dx=Fraction(x,10000);dy=Fraction(y,10000)
    if dx*dx+dy*dy<=Fraction(W,40000*S*S):self.assertGreater(Fraction(a,S*S)+Fraction(d[0],S)*dx+Fraction(d[1],S)*dy,0)
 def test_parent_and_source_centers_differ(self):
  p=np.array([1.,0.]);s=np.array([1.,.004]);v=np.array([0.,.004])
  self.assertLess(np.linalg.norm(v),.005*np.linalg.norm(p));self.assertGreater(np.linalg.norm(s+v-p),.005*np.linalg.norm(p))
 def test_reverse_rounding_bound(self):
  u=Fraction(1,2**24);eta=Fraction(1,S);ss=14*eta;R=Fraction(1,200);M=1+R
  E2=(u*M+ss)/(1-u);Q=(R+E2+ss)/(1-u);Em=u*Q+ss+E2
  base=np.array([1.,0.],dtype='<f4');b=np.float32(.002)
  for i in range(-40,41):
   a=((np.array([1.,i/10000])-base.astype(float))/float(b)).astype('<f4');q=Fraction(float(b))*Fraction(float(a[1]));m=np.asarray(base+b*a,dtype='<f4')
   if sum((Fraction(float(x))-Fraction(float(y)))**2 for x,y in zip(m,base))<=R*R:
    self.assertLessEqual(abs(q),Q);self.assertLessEqual(abs(q-Fraction(float(m[1]))),Em)
if __name__=='__main__':unittest.main()
