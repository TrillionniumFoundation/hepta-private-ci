"""Independent distribution identities, not network-output training tests."""
import math
import unittest
import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr
from moment_edit import bivariate_cdf,rectified_pair,phi,weighted_compress,population_error

class Controls(unittest.TestCase):
    def test_zero_mean_arc_cosine_identity(self):
        rho=np.array([-.999,-.7,0,.4,.999])
        expected=(np.sqrt(1-rho*rho)+(math.pi-np.arccos(rho))*rho)/(2*math.pi)
        actual,_=rectified_pair(np.zeros(5),np.zeros(5),rho)
        np.testing.assert_allclose(actual,expected,atol=2e-13,rtol=2e-12)

    def test_noncentral_cdf_independent_one_dimensional_integral(self):
        for a,b,rho in [(-2.3,.7,.98),(.1,.2,-.999),(1.,1.,.999),(-.8,-1.2,.3)]:
            expected=quad(lambda z:float(phi(z)*ndtr((b-rho*z)/math.sqrt(1-rho*rho))),
                          -np.inf,a,epsabs=2e-12,epsrel=2e-12)[0]
            self.assertAlmostEqual(float(bivariate_cdf(a,b,rho)),expected,places=10)

    def test_rectified_moment_independent_conditional_integral(self):
        for a,b,rho in [(-1.7,.2,.8),(.4,-.7,-.6),(1.,1.,.99)]:
            scale=math.sqrt(1-rho*rho)
            def integrand(z):
                mean=rho*z+b
                return float((z+a)*phi(z)*(scale*phi(mean/scale)+mean*ndtr(mean/scale)))
            expected=quad(integrand,-a,np.inf,epsabs=2e-12,epsrel=2e-12)[0]
            actual,_=rectified_pair(a,b,rho)
            self.assertAlmostEqual(float(actual),expected,places=10)

    def test_perfect_positive_and_negative_correlation(self):
        for a,b,rho in [(.4,-.7,1.),(1.,2.,-1.),(-1.,-2.,-1.)]:
            def integrand(z):return float(max(z+a,0)*max(rho*z+b,0)*phi(z))
            points=sorted([-a,-b/rho]);edges=[-np.inf]+points+[np.inf]
            expected=sum(quad(integrand,lo,hi,epsabs=1e-12)[0] for lo,hi in zip(edges,edges[1:]))
            actual,_=rectified_pair(a,b,rho)
            self.assertAlmostEqual(float(actual),expected,places=11)

    def test_price_derivative_matches_independent_difference(self):
        a,b,rho=.4,-1.2,.3;epsilon=1e-5
        hi,_=rectified_pair(a,b,rho+epsilon);lo,_=rectified_pair(a,b,rho-epsilon)
        derivative=(hi-lo)/(2*epsilon)
        self.assertAlmostEqual(float(derivative),float(bivariate_cdf(a,b,rho)),places=8)

    def test_weighted_rank_solution_known_diagonal_energy(self):
        cov=np.diag(np.linspace(1,4,48));w={"W2":np.vstack((np.diag(np.arange(1,49)),np.zeros((48,48)))),
            "b2":np.zeros(96),"g2":np.ones(96),"v2":np.ones(96)}
        mean=np.linspace(-1,1,48)
        candidate,report=weighted_compress(w,cov,mean)
        expected=sum((np.arange(1,49)**2*np.diag(cov))[:36])/sum(np.arange(1,49)**2*np.diag(cov))
        self.assertAlmostEqual(population_error(w,candidate,cov,mean),expected,places=12)
        np.testing.assert_allclose((candidate["U"]@candidate["V"]-w["W2"])@mean+candidate["b"],0,atol=1e-12)

if __name__=="__main__":unittest.main(verbosity=2)
