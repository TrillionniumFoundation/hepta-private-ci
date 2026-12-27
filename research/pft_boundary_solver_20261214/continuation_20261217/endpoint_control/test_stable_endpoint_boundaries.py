"""Regressions for observed v1 failures; independent decimal/RK4 checks."""
from decimal import Decimal, localcontext
from fractions import Fraction
import math
import unittest

from endpoint_controls import (AffineScalarPath, AffineSharedPath,
                               HomogeneousPath, NumericalRangeError,
                               UnreachableEndpoints)
from shared_affine_moments import EndpointMoments, InconsistentEndpoints


def decimal_energy(displacements, horizon):
    with localcontext() as context:
        context.prec = 100
        value = sum((Decimal.from_float(v) ** 2 for v in displacements), Decimal(0))
        return float(value / (2 * Decimal.from_float(horizon)))


def decimal_muldiv(values, divisor):
    with localcontext() as context:
        context.prec = 100
        value = Decimal(1)
        for factor in values:
            value *= Decimal.from_float(factor)
        return float(value / Decimal.from_float(divisor))


def integrate_affine_flow(path, steps=12000):
    # Integrate the complete two-coefficient flow independently of flow().
    m, c = 1.0, 0.0
    dt = path.horizon / steps
    def rhs(t, x, y):
        a, b = path.control(t)
        return a*x, a*y+b
    for k in range(steps):
        t = path.horizon*k/steps
        mid = path.horizon*(k+0.5)/steps
        right = path.horizon*(k+1)/steps
        p = rhs(t,m,c)
        q = rhs(mid,m+dt*p[0]/2,c+dt*p[1]/2)
        r = rhs(mid,m+dt*q[0]/2,c+dt*q[1]/2)
        s = rhs(right,m+dt*r[0],c+dt*r[1])
        m += dt*(p[0]+2*q[0]+2*r[0]+s[0])/6
        c += dt*(p[1]+2*q[1]+2*r[1]+s[1])/6
    return m, c


class StableEndpointBoundaryTests(unittest.TestCase):
    def close(self, actual, expected, relative=3e-12, absolute=0.0):
        self.assertTrue(math.isfinite(actual), (actual, expected))
        tolerance = max(absolute, relative*abs(expected), 8*math.ulp(expected))
        self.assertLessEqual(abs(actual-expected), tolerance, (actual, expected, tolerance))

    def test_observed_shared_contraction_sign_and_endpoint_failures(self):
        for scale in (1e-4,1e-6,1e-8,1e-10,1e-100,1e-300):
            with self.subTest(scale=scale):
                path = AffineSharedPath.from_flow(scale,0)
                self.assertEqual(path.flow(1),(scale,0.0))
                for fraction in (0.0,0.25,0.5,0.75,1.0):
                    m,c = path.flow(fraction)
                    a,b = path.control(fraction)
                    md,cd = path.flow_derivative(fraction)
                    self.assertGreater(m,0)
                    self.assertLess(a,0)
                    self.close(m,math.exp(fraction*math.log(scale)))
                    self.close(a,math.log(scale))
                    self.close(md,decimal_muldiv((math.log(scale),m),1.0))
                    self.assertEqual((c,b,cd),(0.0,0.0,0.0))

    def test_smallest_positive_float_is_not_mathematically_unreachable(self):
        scale = math.ulp(0.0)
        path = AffineSharedPath.from_flow(scale,0)
        self.assertEqual(path.flow(1),(scale,0.0))
        self.assertGreater(path.flow(0.5)[0],0)
        self.close(path.control(1)[0],math.log(scale))
        self.close(path.energy,decimal_energy((math.log(scale),),1.0))
        self.assertLess(path.flow_derivative(1)[0],0)

    def test_huge_horizon_uses_normalized_time(self):
        for scale,shift in ((1e-10,0.0),(1e-10,2.0),(1e100,-3.0)):
            with self.subTest(scale=scale,shift=shift):
                normal = AffineSharedPath.from_flow(scale,shift,1.0)
                long = AffineSharedPath.from_flow(scale,shift,1e308)
                for fraction in (0.0,0.25,0.5,0.75,1.0):
                    for actual,expected in zip(long.flow(fraction*1e308),normal.flow(fraction)):
                        self.close(actual,expected)
                self.close(long.energy,decimal_energy((normal.distance,),1e308))
        # This product D*time overflowed in v1 despite a finite normalized time.
        self.close(AffineSharedPath.from_flow(1e-10,0,1e308).flow(5e307)[0],1e-5)

    def test_observed_energy_tiny_and_huge_horizons(self):
        for horizon in (1e-308,1e308):
            cases = (
                (HomogeneousPath.from_endpoints([1.0],[2.0],horizon),(math.log(2.0),)),
                (AffineScalarPath.from_endpoints(0.0,1.0,horizon),(math.asinh(1.0),)),
                (AffineSharedPath.from_flow(2.0,0.0,horizon),(math.log(2.0),)),
                (HomogeneousPath.from_endpoints([1.0,0.0],[0.0,2.0],horizon),
                 (math.log(2.0),math.pi/2)),
            )
            for path,lengths in cases:
                with self.subTest(path=type(path).__name__,horizon=horizon):
                    expected = decimal_energy(lengths,horizon)
                    self.assertGreater(expected,0)
                    self.close(path.energy,expected,relative=8e-15)

    def test_true_energy_range_limits_are_explicit(self):
        for path in (
            HomogeneousPath.from_endpoints([1.0],[2.0],math.ulp(0.0)),
            AffineScalarPath.from_endpoints(0.0,1.0,math.ulp(0.0)),
            AffineSharedPath.from_flow(2.0,0.0,math.ulp(0.0)),
            AffineScalarPath.from_endpoints(0.0,1e-200,1e308),
        ):
            with self.subTest(path=type(path).__name__,horizon=path.horizon):
                with self.assertRaises(NumericalRangeError):
                    _ = path.energy

    def test_representable_derivative_does_not_require_representable_rate(self):
        path = AffineSharedPath.from_flow(1e-10,0,1e-308)
        with self.assertRaises(NumericalRangeError):
            path.control(0)
        actual,_ = path.flow_derivative(path.horizon)
        expected = decimal_muldiv((math.log(path.scale),path.scale),path.horizon)
        self.close(actual,expected)

    def test_observed_single_affine_intermediate_sinh_overflow(self):
        for sign in (-1.0,1.0):
            x,y = sign*1e200,-sign*1e200
            path = AffineScalarPath.from_endpoints(x,y)
            m,c = path.flow(1)
            self.close(m,1.0)
            self.close(c,-2*x)
            self.assertEqual(path.state(0),x)
            self.assertEqual(path.state(1),y)
            middle_m,middle_c = path.flow(0.5)
            self.close(middle_m,1e-200)
            self.close(middle_c,-sign)
            self.assertEqual(path.state(0.5),0)
            a,b = path.control(0.5)
            self.assertEqual(a,0)
            self.close(b,-2*math.asinh(x))


    def test_tiny_distance_with_tiny_horizon_retains_small_control_component(self):
        shift,horizon = 1e-200,1e-308
        path = AffineSharedPath.from_flow(1.0,shift,horizon)
        with localcontext() as context:
            context.prec = 100
            c = Decimal.from_float(shift)
            t = Decimal.from_float(horizon)
            expected_a = float(-c*c/(2*t))
            expected_b = float(c/t)
            expected_energy = float(c*c/(2*t))
        a,b = path.control(0)
        self.close(a,expected_a)
        self.close(b,expected_b)
        self.close(path.energy,expected_energy)
        md,cd = path.flow_derivative(0)
        self.close(md,expected_a)
        self.close(cd,expected_b)
        self.close(path.control(horizon)[0],-expected_a)
        self.assertLessEqual(abs(path.control(horizon/2)[0]),3e-12*abs(expected_a))

    def test_large_flow_coefficients_do_not_square_in_binary64(self):
        for scale,shift in ((1e100,1e200),(1e200,-1e100)):
            with self.subTest(scale=scale,shift=shift):
                path = AffineSharedPath.from_flow(scale,shift)
                self.assertEqual(path.flow(1),(scale,shift))
                for fraction in (0.0,0.25,0.5,0.75,1.0):
                    m,c = path.flow(fraction)
                    self.assertGreater(m,0)
                    self.assertTrue(math.isfinite(c))
                    a,b = path.control(fraction)
                    self.close(math.hypot(a,b),path.distance)
                    md,cd = path.flow_derivative(fraction)
                    self.assertTrue(math.isfinite(md))
                    self.assertTrue(math.isfinite(cd))

    def test_shared_strong_contraction_complete_flow_rk4(self):
        path = AffineSharedPath.from_flow(1e-10,2.0,1.7)
        actual_m,actual_c = integrate_affine_flow(path)
        self.close(actual_m,path.scale,relative=3e-9)
        self.close(actual_c,path.shift,relative=3e-10)
        # This tests the path derivatives as well as the final-value API.
        for fraction in (0.0,0.1,0.5,0.9,1.0):
            time = path.horizon*fraction
            m,c = path.flow(time)
            md,cd = path.flow_derivative(time)
            a,b = path.control(time)
            self.close(md,a*m,absolute=1e-12)
            self.close(cd,a*c+b,absolute=1e-11)

    def test_scalar_homogeneous_flow_retains_tiny_positive_scale(self):
        path = HomogeneousPath.from_endpoints([1.0],[1e-200])
        result = float(path.flow(1)[0,0])
        self.assertGreater(result,0)
        self.close(result,1e-200)
        self.close(float(path.state(1)[0]),1e-200)

    def test_positive_exact_scale_underflow_is_numerical_not_unreachable(self):
        for scale in (Fraction(1,10**400),Fraction(10**400,1)):
            moments = EndpointMoments.from_rows('same-coordinate-v2',
                                               [('a',0,0),('b',1,scale)])
            with self.assertRaises(NumericalRangeError) as result:
                moments.solve()
            self.assertNotIsInstance(result.exception,UnreachableEndpoints)
            with self.assertRaises(NumericalRangeError):
                AffineSharedPath.from_flow(scale,0)

    def test_exact_shift_and_single_endpoint_range_failures_are_separate(self):
        for shift in (Fraction(1,10**400),Fraction(10**400,1)):
            moments = EndpointMoments.from_rows('same-coordinate-v2',
                                               [('a',0,shift),('b',1,1+shift)])
            with self.assertRaises(NumericalRangeError):
                moments.solve()
            one = EndpointMoments.from_rows('same-coordinate-v2',[('only',shift,0)])
            with self.assertRaises(NumericalRangeError):
                one.solve()

    def test_true_mathematical_rejections_remain_mathematical(self):
        for scale in (Fraction(0),Fraction(-1),Fraction(-1,10**400)):
            moments = EndpointMoments.from_rows('same-coordinate-v2',
                                               [('a',0,0),('b',1,scale)])
            with self.assertRaises(UnreachableEndpoints):
                moments.solve()
        with self.assertRaises(InconsistentEndpoints):
            EndpointMoments.from_rows('v2',[('a',0,0),('b',0,1)]).solve()
        with self.assertRaises(UnreachableEndpoints):
            HomogeneousPath.from_endpoints([1.0],[-1.0])

    def test_distinct_endpoints_collapsing_in_coordinates_are_not_false_solutions(self):
        for x in (1e200,-1e200):
            y = math.nextafter(x,math.inf)
            self.assertNotEqual(x,y)
            self.assertEqual(math.asinh(x),math.asinh(y))
            with self.assertRaises(NumericalRangeError):
                AffineScalarPath.from_endpoints(x,y)
            self.assertEqual(math.log(abs(x)),math.log(abs(y)))
            with self.assertRaises(NumericalRangeError):
                HomogeneousPath.from_endpoints([x],[y])

    def test_unrepresentable_control_is_explicit(self):
        path = AffineSharedPath.from_flow(1.0,1e-300,1e308)
        with self.assertRaises(NumericalRangeError):
            path.control(0)
        with self.assertRaises(NumericalRangeError):
            HomogeneousPath.from_endpoints([1e308]*4,[1.0]*4)


if __name__ == '__main__':
    unittest.main(verbosity=2)
