import math
import unittest
import numpy as np
from endpoint_controls import AffineScalarPath, AffineSharedPath, UnreachableEndpoints
from test_endpoint_controls import integrate_rk4


class SharedAffineTests(unittest.TestCase):
    def test_endpoints_and_constant_energy(self):
        rng = np.random.default_rng(190123)
        for _ in range(120):
            scale,shift = math.exp(rng.uniform(-2,2)),rng.uniform(-3,3)
            path = AffineSharedPath.from_flow(scale,shift,1.7)
            np.testing.assert_allclose(path.flow(0),[1,0],atol=2e-13)
            np.testing.assert_allclose(path.flow(1.7),[scale,shift],rtol=2e-13,atol=2e-13)
            for t in (0,0.3,0.8,1.7):
                m,c = path.flow(t)
                md,cd = path.flow_derivative(t)
                a,b = path.control(t)
                self.assertGreater(m,0)
                np.testing.assert_allclose([md,cd],[a*m,a*c+b],rtol=4e-12,atol=4e-12)
                self.assertAlmostEqual((a*a+b*b)/2,path.energy/path.horizon,places=10)

    def test_shared_sample_rk4(self):
        for scale,shift in ((2,1),(0.4,-2),(1,3),(3,0),(1,0)):
            path = AffineSharedPath.from_flow(scale,shift,1.9)
            inputs = np.array([-3,-1,0,1,2.5,5])
            outputs = integrate_rk4(lambda t,h:path.control(t)[0]*h+path.control(t)[1],
                                    inputs,path.horizon,steps=800)
            np.testing.assert_allclose(outputs,scale*inputs+shift,rtol=2e-10,atol=2e-10)

    def test_single_pair_recovers_asinh_solution(self):
        rng = np.random.default_rng(190124)
        for _ in range(120):
            x,y = rng.uniform(-5,5,size=2)
            single = AffineScalarPath.from_endpoints(x,y,1.8)
            scale = math.sqrt((1+y*y)/(1+x*x))
            shared = AffineSharedPath.from_flow(scale,y-scale*x,1.8)
            self.assertAlmostEqual(single.energy,shared.energy,places=11)
            for t in (0,0.4,1.2,1.8):
                np.testing.assert_allclose(single.flow(t),shared.flow(t),rtol=3e-12,atol=3e-12)
                np.testing.assert_allclose(single.control(t),shared.control(t),rtol=3e-12,atol=3e-12)

    def test_constant_controls_are_no_better(self):
        rng = np.random.default_rng(190125)
        for _ in range(120):
            scale,shift = math.exp(rng.uniform(-2,2)),rng.uniform(-3,3)
            path = AffineSharedPath.from_flow(scale,shift,1.4)
            a = math.log(scale)/path.horizon
            b = shift*a/(scale-1) if scale != 1 else shift/path.horizon
            self.assertGreaterEqual((a*a+b*b)*path.horizon/2+2e-12,path.energy)
        # To translate all samples by 2, the optimal shared flow transiently
        # contracts before re-expanding; constant translation is suboptimal.
        path = AffineSharedPath.from_flow(1,2)
        self.assertLess(path.flow(0.5)[0],1)
        self.assertLess(path.energy,2)

    def test_unreachable_and_identity(self):
        for scale in (0,-1):
            with self.assertRaises(UnreachableEndpoints):
                AffineSharedPath.from_flow(scale,2)
        path = AffineSharedPath.from_flow(1,0)
        self.assertEqual(path.energy,0)
        self.assertEqual(path.control(0.5),(0.0,0.0))
        self.assertEqual(path.flow(0.5),(1.0,0.0))


if __name__ == '__main__':
    unittest.main(verbosity=2)
