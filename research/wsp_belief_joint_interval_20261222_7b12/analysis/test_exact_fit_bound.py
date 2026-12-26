"""Known optima and deliberately invalid dual suggestions for exact bounds."""
from fractions import Fraction as F
import unittest
import numpy as np
from exact_fit_bound import lower_bounds,objective


class Bounds(unittest.TestCase):
    def test_known_box_optimum(self):
        a=np.array([[-1.,0.]]); b=np.array([0.]); phi=np.array([[1.,0.]]); target=np.array([.4])
        marginals=[0.,-0.0000005,0.,0.,0.,0.,-1.]
        lower,hinge,_=lower_bounds(a,b,phi,target,marginals)
        upper,_=objective(a,b,phi,target,[F(1,16),F(0)])
        self.assertLessEqual(lower,upper)
        self.assertLess(upper-lower,F(1,10**18))
        self.assertEqual(hinge,0)

    def test_exact_infeasible_box(self):
        a=np.array([[1.],[-1.]]); b=np.array([-.1,-.1]); phi=np.array([[0.]]); target=np.array([0.])
        lower,hinge,_=lower_bounds(a,b,phi,target,[-50.,-50.,0.,0.,0.,0.])
        self.assertEqual(hinge,F(.1))
        for numerator in range(-16,17):
            upper,actual=objective(a,b,phi,target,[F(numerator,256)])
            self.assertLessEqual(lower,upper); self.assertLessEqual(hinge,actual)

    def test_invalid_duals_clipped_before_use(self):
        a=np.array([[-1.,0.]]); b=np.array([0.]); phi=np.array([[1.,0.]]); target=np.array([.4])
        for sign in (-1,1):
            lower,hinge,_=lower_bounds(a,b,phi,target,[sign*1000.]*7)
            for i in range(-4,5):
                upper,actual=objective(a,b,phi,target,[F(i,64),F(1,32)])
                self.assertLessEqual(lower,upper); self.assertLessEqual(hinge,actual)


if __name__=='__main__': unittest.main()
