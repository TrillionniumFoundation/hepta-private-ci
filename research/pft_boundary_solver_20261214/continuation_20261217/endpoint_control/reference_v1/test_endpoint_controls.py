"""Independent endpoint, dynamics, shared-flow and variational checks."""
import math
import unittest
import numpy as np
from endpoint_controls import AffineScalarPath, HomogeneousPath, UnreachableEndpoints


def integrate_rk4(rhs, initial, horizon, steps=400):
    value = np.array(initial, dtype=np.float64, copy=True)
    for k in range(steps):
        left, mid, right = horizon*k/steps, horizon*(k+0.5)/steps, horizon*(k+1)/steps
        dt = right-left
        k1 = rhs(left, value)
        k2 = rhs(mid, value+dt*k1/2)
        k3 = rhs(mid, value+dt*k2/2)
        k4 = rhs(right, value+dt*k3)
        value += dt*(k1+2*k2+2*k3+k4)/6
    return value


class EndpointControlTests(unittest.TestCase):
    def test_homogeneous_random_endpoints_rank_one(self):
        rng = np.random.default_rng(20261217)
        for _ in range(120):
            d = int(rng.integers(2,10))
            x,y = rng.normal(size=d),rng.normal(size=d)
            p = HomogeneousPath.from_endpoints(x,y,rng.uniform(0.2,3.0))
            np.testing.assert_allclose(p.state(0),x,rtol=2e-13,atol=2e-13)
            np.testing.assert_allclose(p.state(p.horizon),y,rtol=2e-13,atol=2e-13)
            for t in (0,p.horizon*0.37,p.horizon):
                a,h = p.control(t),p.state(t)
                np.testing.assert_allclose(a@h,p.state_derivative(t),rtol=3e-13,atol=3e-13)
                self.assertLessEqual(np.linalg.matrix_rank(a),1)
                self.assertAlmostEqual(np.sum(a*a)/2,p.energy/p.horizon,places=11)

    def test_homogeneous_pmp(self):
        path = HomogeneousPath.from_endpoints([2,-1,3],[-1,4,2],2.3)
        for t in np.linspace(0.2,2.1,11):
            h,p = path.state(t),path.costate(t)
            np.testing.assert_allclose(path.state_derivative(t),-(h@h)*p,rtol=2e-13,atol=2e-13)
            dt = 2e-6
            dp = (path.costate(t+dt)-path.costate(t-dt))/(2*dt)
            np.testing.assert_allclose(dp,(p@p)*h,rtol=1e-7,atol=1e-9)
            np.testing.assert_allclose(path.control(t),-np.outer(p,h),rtol=2e-13,atol=2e-13)

    def test_homogeneous_shared_flow_ode(self):
        p = HomogeneousPath.from_endpoints([1,0,0],[0,2,0],1.7)
        actual = integrate_rk4(lambda t,f:p.control(t)@f,np.eye(3),p.horizon)
        np.testing.assert_allclose(actual,p.flow(p.horizon),rtol=3e-10,atol=3e-10)
        np.testing.assert_allclose(actual@p.x,p.y,rtol=3e-10,atol=3e-10)
        np.testing.assert_allclose(actual@[0,0,1],[0,0,1],atol=1e-14)
        self.assertGreater(np.linalg.det(actual),0)
        self.assertGreater(np.linalg.norm(actual@[0,1,0]-[0,1,0]),1)

    def test_homogeneous_same_radius_limit(self):
        p = HomogeneousPath.from_endpoints([1,0],[0,1])
        np.testing.assert_allclose(p.flow(1),[[0,-1],[1,math.pi/2]],atol=2e-15)
        self.assertAlmostEqual(p.energy,math.pi**2/8,places=14)

    def test_homogeneous_degenerate_cases(self):
        for x,y in (([2.0],[6.0]),([-2.0],[-6.0]),([1.,2.],[3.,6.])):
            p = HomogeneousPath.from_endpoints(x,y,2)
            self.assertEqual(p.angular_rate,0)
            np.testing.assert_allclose(p.flow(2)@x,y,atol=1e-14)
            self.assertAlmostEqual(p.energy,math.log(3)**2/4)
        p = HomogeneousPath.from_endpoints([1,0,0],[-2,0,0])
        self.assertTrue(p.antipodal)
        np.testing.assert_allclose(p.state(1),[-2,0,0],atol=1e-14)
        p = HomogeneousPath.from_endpoints([0,0],[0,0])
        self.assertEqual(p.energy,0)
        np.testing.assert_array_equal(p.flow(1),np.eye(2))
        for x,y in (([1],[-1]),([0,0],[1,0]),([1,0],[0,0])):
            with self.assertRaises(UnreachableEndpoints):
                HomogeneousPath.from_endpoints(x,y)

    def test_homogeneous_variational_energy(self):
        p = HomogeneousPath.from_endpoints([1,0],[0,2],1.4)
        t = np.linspace(0,p.horizon,4097)
        for amplitude in (0.03,0.2,-0.5):
            bump = amplitude*2*math.pi/p.horizon*np.cos(2*math.pi*t/p.horizon)
            actual = np.trapezoid(((p.radial_rate+bump)**2+(p.angular_rate+0.7*bump)**2)/2,t)
            self.assertAlmostEqual(actual-p.energy,1.49*amplitude**2*math.pi**2/p.horizon,places=11)
            self.assertGreater(actual,p.energy)

    def test_affine_random_endpoints_dynamics(self):
        rng = np.random.default_rng(190122)
        pairs = [(0,2),(3,-2),(-2,0),(0,0)]
        pairs.extend(rng.uniform(-20,20,size=(120,2)))
        for x,y in pairs:
            p = AffineScalarPath.from_endpoints(x,y,1.9)
            self.assertAlmostEqual(p.state(0),x,places=12)
            self.assertAlmostEqual(p.state(1.9),y,places=12)
            for t in (0,0.6,1.9):
                a,b = p.control(t)
                self.assertAlmostEqual(a*p.state(t)+b,p.state_derivative(t),places=11)
                self.assertAlmostEqual((a*a+b*b)/2,p.energy/1.9,places=12)

    def test_affine_pmp(self):
        path = AffineScalarPath.from_endpoints(-2,3,1.7)
        for t in np.linspace(0.1,1.6,13):
            h,p = path.state(t),path.costate(t)
            self.assertAlmostEqual(path.state_derivative(t),-(1+h*h)*p,places=12)
            dt = 1e-6
            dp = (path.costate(t+dt)-path.costate(t-dt))/(2*dt)
            self.assertAlmostEqual(dp,h*p*p,places=7)
            a,b = path.control(t)
            self.assertAlmostEqual(a,-p*h,places=12)
            self.assertAlmostEqual(b,-p,places=12)

    def test_affine_shared_flow_ode(self):
        p = AffineScalarPath.from_endpoints(0,2,1.3)
        initial = np.array([-3,-1,0,1,5],dtype=float)
        actual = integrate_rk4(lambda t,h:p.control(t)[0]*h+p.control(t)[1],initial,p.horizon)
        m,c = p.flow(p.horizon)
        np.testing.assert_allclose(actual,m*initial+c,rtol=2e-11,atol=2e-11)
        self.assertAlmostEqual(m,math.sqrt(5),places=13)
        self.assertAlmostEqual(c,2,places=13)
        self.assertGreater(abs(m+c-1),3)

    def test_affine_variational_energy(self):
        p = AffineScalarPath.from_endpoints(-3,2,1.4)
        t = np.linspace(0,p.horizon,4097)
        amplitude = 0.4
        bump = amplitude*2*math.pi/p.horizon*np.cos(2*math.pi*t/p.horizon)
        energy = np.trapezoid((p.speed+bump)**2/2,t)
        self.assertAlmostEqual(energy-p.energy,amplitude**2*math.pi**2/p.horizon,places=11)

    def test_endpoint_solution_does_not_guarantee_retention(self):
        p = HomogeneousPath.from_endpoints([1,0],[0,1])
        # A constant planar rotation reaches the same endpoint at twice the cost.
        self.assertAlmostEqual((math.pi/2)**2,2*p.energy,places=13)
        m,c = AffineScalarPath.from_endpoints(0,2).flow(1)
        self.assertNotAlmostEqual(m+c,1)

    def test_invalid_inputs_times(self):
        for horizon in (0,-1,math.inf,math.nan):
            with self.assertRaises(ValueError):
                AffineScalarPath.from_endpoints(0,1,horizon)
        for x,y in (([],[]),([1,2],[1]),([math.nan],[1])):
            with self.assertRaises(ValueError):
                HomogeneousPath.from_endpoints(x,y)
        p = HomogeneousPath.from_endpoints([1,0],[0,1])
        for t in (-0.1,1.1,math.nan):
            with self.assertRaises(ValueError):
                p.state(t)


if __name__ == '__main__':
    unittest.main(verbosity=2)
