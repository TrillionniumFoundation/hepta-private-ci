"""Independent exact-rational F64 emulator controls; no actual model or solver."""
from fractions import Fraction as F
import itertools
import unittest
from enclosure import enclose, NORMAL_MIN as T, MAX_FINITE

ETA = F(1, 1 << 1074)
MODES = ("nearest", "up", "down", "zero")


def power2(exponent):
    return F(1 << exponent) if exponent >= 0 else F(1, 1 << -exponent)


def rounded(value, mode):
    """Integer quotient/remainder rounding, without using host FP arithmetic."""
    if mode not in MODES:
        raise ValueError("rounding mode")
    if not value:
        return F(0)
    sign = 1 if value > 0 else -1
    magnitude = abs(value)
    exponent = magnitude.numerator.bit_length()-magnitude.denominator.bit_length()
    if magnitude < power2(exponent):
        exponent -= 1
    quantum = power2(max(exponent, -1022)-52)
    scaled = magnitude/quantum
    integer, remainder = divmod(scaled.numerator, scaled.denominator)
    if mode == "nearest":
        twice = 2*remainder
        increment = twice > scaled.denominator or (
            twice == scaled.denominator and integer % 2 == 1)
    else:
        increment = remainder != 0 and (
            (mode == "up" and sign > 0) or (mode == "down" and sign < 0))
    result = sign*(integer+int(increment))*quantum
    if abs(result) > MAX_FINITE:
        raise OverflowError("emulated F64 overflow")
    return result


def operation(left, right, kind, mode, ftz, daz):
    if daz:
        left = F(0) if 0 < abs(left) < T else left
        right = F(0) if 0 < abs(right) < T else right
    exact = left*right if kind == "multiply" else left+right
    result = rounded(exact, mode)
    return F(0) if ftz and 0 < abs(result) < T else result


def dot(words, hidden, mode, ftz, daz, tree):
    values = [operation(a,b,"multiply",mode,ftz,daz) for a,b in zip(words,hidden)]
    if tree == "sequential":
        total = F(0)
        for value in values:
            total = operation(total,value,"add",mode,ftz,daz)
        return total
    while len(values) > 1:
        values = [operation(values[i],values[i+1],"add",mode,ftz,daz)
                  if i+1 < len(values) else values[i]
                  for i in range(0,len(values),2)]
    return operation(F(0),values[0],"add",mode,ftz,daz)


def profile(words):
    return [list(words),[0.]*49,[0.]*49]


class EnclosureTests(unittest.TestCase):
    def test_integer_rounding_ties_and_all_directions(self):
        midpoint = F(1)+power2(-53)
        self.assertEqual(rounded(midpoint,"nearest"),1)
        self.assertEqual(rounded(midpoint,"up"),1+power2(-52))
        self.assertEqual(rounded(midpoint,"down"),1)
        self.assertEqual(rounded(-midpoint,"zero"),-1)
        self.assertEqual(rounded(-midpoint,"down"),-1-power2(-52))
        self.assertEqual(rounded(F(1)+3*power2(-53),"nearest"),1+power2(-51))

    def test_subnormal_halfway_and_normal_boundary_rounding(self):
        self.assertEqual(rounded(ETA/2,"nearest"),0)
        self.assertEqual(rounded(ETA/2,"up"),ETA)
        self.assertEqual(rounded(-ETA/2,"down"),-ETA)
        self.assertEqual(rounded(T-ETA/2,"nearest"),T)
        self.assertEqual(rounded(T-ETA/2,"zero"),T-ETA)

    def test_daz_on_two_add_operands_needs_more_than_one_normal_minimum(self):
        x = T-ETA
        actual = operation(x,x,"add","nearest",False,True)
        self.assertEqual(actual,0)
        self.assertGreater(abs(actual-2*x),T)
        self.assertLess(abs(actual-2*x),4*T)

    def test_normal_inputs_can_create_ftz_loss_beyond_gradual_bound(self):
        words = [float(T)]+[0.]*48
        hidden = [.5]+[0.]*47+[1.]
        bounds = enclose(profile(words),hidden)
        actual = dot(list(map(F,words)),list(map(F,hidden)),
                     "nearest",True,False,"sequential")
        exact = T/2
        self.assertEqual(actual,0)
        unit = F(1,1 << 53); denominator = 1-98*unit
        gradual = (98*unit*bounds["rows"][0]["absolute_sum_upper"]+98*ETA)/denominator
        self.assertGreater(abs(actual-exact),gradual)
        self.assertLessEqual(abs(actual-exact),bounds["rows"][0]["error"])

    def test_uniform_ball_enclosure_all_modes_flushes_and_reduction_orders(self):
        cases = [
            ([1e16,1.,-1e16]+[0.]*46,[1.]*49),
            ([float(T-ETA),float(T-ETA),-float(T)]+[0.]*46,[1.]*49),
            ([1.,float(2**-53),-1.,float(T)]+[0.]*45,[1.]*49),
            ([.75]+[0.]*47+[.5],[.5]+[0.]*47+[1.]),
        ]
        checked = 0
        for words,hidden in cases:
            bound = enclose(profile(words),hidden)
            parent = list(map(F,words)); h = list(map(F,hidden))
            shifts = [F(0)]
            if bound["radius_squared"] >= F(1,64)**2:
                shifts += [F(1,64),-F(1,64)]
            for shift in shifts:
                candidate = parent.copy();candidate[-1] += shift
                self.assertLessEqual(shift*shift,bound["radius_squared"])
                exact = sum((a*b for a,b in zip(candidate,h)),F(0))
                for mode,ftz,daz,tree in itertools.product(
                        MODES,(False,True),(False,True),("sequential","pairwise")):
                    actual = dot(candidate,h,mode,ftz,daz,tree)
                    self.assertLessEqual(abs(actual-exact),bound["rows"][0]["error"])
                    checked += 1
        self.assertEqual(checked,320)

    def test_uniform_error_dominates_the_conditional_rn_gradual_error(self):
        words = [1.,-.5,.25]+[0.]*45+[.75]
        bounds = enclose(profile(words),[1.]*49)
        unit = F(1,1 << 53); denominator = 1-98*unit
        for row in bounds["rows"]:
            old = (98*unit*row["absolute_sum_upper"]+98*ETA)/denominator
            self.assertGreaterEqual(row["error"],old)

    def test_shape_nonfinite_and_uniform_overflow_refuse(self):
        with self.assertRaises(ValueError):
            enclose([[0.]*49]*3,[0.]*49)
        with self.assertRaises(ValueError):
            enclose(profile([float("nan")]+[0.]*48),[1.]*49)
        with self.assertRaises(OverflowError):
            enclose(profile([float(MAX_FINITE)]*49),[1.]*49)

    def test_scope_does_not_authenticate_model_terminal_or_candidate(self):
        record = enclose(profile([.75]+[0.]*48),[1.]*49)
        self.assertFalse(record["hardware_authenticated"])
        self.assertFalse(record["terminal_scores_enclosed"])
        self.assertFalse(record["candidate_validated"])


if __name__ == "__main__":
    unittest.main()
