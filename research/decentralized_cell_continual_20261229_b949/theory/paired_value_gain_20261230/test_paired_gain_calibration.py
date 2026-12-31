"""Deterministic arithmetic checks, not sampled calibration or model training."""
import itertools
import json
from fractions import Fraction as F
from math import comb
import unittest
from paired_value_gain import Interval, ClipProfile
from paired_gain_calibration import (MAX_SAMPLES, rational_radius,
    mean_square_difference, paired_moment_bounds, calibrated_backup_gain)

COUNTS = {"radius_cases": 0, "mean_polygons": 0, "contained_grid_points": 0,
          "binomial_distributions": 0, "binomial_terms": 0, "moment_batches": 0}
RESULTS = []
ZERO = Interval(F(0), F(0))
PROFILE = ClipProfile.ndu(magnitude=F(1), rho=F(1), lam=F(0),
                         threshold=Interval(F(-2), F(-2)))


def contains(interval, value):
    return interval.lo <= value <= interval.hi


def observe(left, right, scale=2):
    COUNTS["moment_batches"] += 1
    return paired_moment_bounds(tuple(left), tuple(right), scale=scale,
        magnitude_units=scale, proposal=1, delta=F(1, 20))


def gain(bounds, beta=F(1), fee=ZERO, cost=ZERO):
    return calibrated_backup_gain(bounds, PROFILE, beta=beta, old_fee=fee,
                                  fee_difference=ZERO, root_cost_difference=cost)


class CalibrationTests(unittest.TestCase):
    def test_global_budget_and_outward_rational_radius(self):
        delta = F(1, 20)
        spent = sum(delta / (3*j*(j+1)*n*(n+1))
                    for j in range(1, 17) for n in range(1, 33) for _ in range(3))
        self.assertEqual(spent, delta * F(16, 17) * F(32, 33))
        self.assertLess(spent, delta)
        self.assertGreater(F(1)+F(7,10)+F(49,200)+F(343,6000), 2)
        for j, n, alpha in itertools.product((1, 3, 127), (1, 2, 4096), (delta, F(1,1000))):
            radius, exponent, square = rational_radius(j, n, alpha)
            ratio = F(6*j*(j+1)*n*(n+1)) / alpha
            self.assertLessEqual(ratio, 2**exponent)
            self.assertGreater(ratio, 2**(exponent-1))
            self.assertGreaterEqual(radius*radius, square)
            self.assertLess((radius-F(1,1<<24))**2, square)
            COUNTS["radius_cases"] += 1

    def test_coherent_polygon_contains_every_fixed_grid_probe(self):
        means = tuple(F(k,4) for k in range(-4,1))
        differences = tuple(F(k,2) for k in range(-2,3))
        probes = [(F(x,8),F(y,8)) for x in range(-8,1) for y in range(-8,9)
                  if -1 <= F(x+y,8) <= 0]
        for a,b in itertools.combinations_with_replacement(means,2):
            for d,e in itertools.combinations_with_replacement(differences,2):
                points = [(x,y) for x,y in probes if a <= x <= b and d <= y <= e]
                if not points:
                    with self.assertRaises(ValueError):
                        mean_square_difference(Interval(a,b),Interval(d,e),F(1))
                    continue
                interval = mean_square_difference(Interval(a,b),Interval(d,e),F(1))
                COUNTS["mean_polygons"] += 1
                for x,y in points:
                    self.assertTrue(contains(interval,2*x*y+y*y))
                    COUNTS["contained_grid_points"] += 1

    def test_shared_mean_constraint_tightens_square_difference(self):
        actual = mean_square_difference(Interval(F(-1),F(-1,2)),
                                       Interval(F(1,4),F(1)),F(1))
        self.assertEqual(actual, Interval(F(-1),F(-3,16)))
        self.assertEqual(mean_square_difference(Interval(F(-1,2),F(-1,2)),
            Interval(F(0),F(0)),F(1)), ZERO)

    def test_exact_binomial_tails_obey_the_allocated_fixed_time_budget(self):
        delta = F(1,20)
        for n in (32,128,512):
            radius, _, _ = rational_radius(1,n,delta)
            tail = sum(comb(n,k) for k in range(n+1) if abs(F(k,n)-F(1,2)) > radius)
            probability = F(tail, 1<<n)
            budget = delta / (3*1*2*n*(n+1))
            self.assertLessEqual(probability,budget)
            COUNTS["binomial_distributions"] += 1
            COUNTS["binomial_terms"] += n+1
            RESULTS.append({"kind":"exact_fixed_time_binomial_tail","n":n,
                "tail_probability":str(probability),"allocated_budget":str(budget)})

    def test_signed_gain_clipping_and_full_additive_cost_on_fixed_census(self):
        short_old = (-2,)*8 + (0,)*9
        short_new = (-1,)*17
        small = observe(short_old,short_new)
        self.assertLessEqual(gain(small).lo,0)
        old = short_old * 3855
        new = short_new * 3855
        self.assertEqual(len(old),65535)
        positive = observe(old,new)
        self.assertTrue(contains(positive.mean_difference,F(-1,34)))
        self.assertTrue(contains(positive.variance_difference,F(-72,289)))
        result = gain(positive)
        self.assertGreater(result.lo,0)
        self.assertTrue(contains(result,F(3,68)))
        reverse = gain(observe(new,old))
        self.assertLess(reverse.hi,0)
        self.assertTrue(contains(reverse,F(-3,68)))
        self.assertEqual(gain(positive,fee=Interval(F(2),F(2))),ZERO)
        after_cost = gain(positive,cost=Interval(F(1,8),F(1,8)))
        self.assertLess(after_cost.hi,0)
        RESULTS.append({"kind":"fixed_repeated_census_not_iid_experiment","n":len(old),
            "positive":[str(result.lo),str(result.hi)],"truth":str(F(3,68)),
            "reverse":[str(reverse.lo),str(reverse.hi)],
            "after_additional_root_cost":[str(after_cost.lo),str(after_cost.hi)]})

    def test_reusing_selection_data_can_produce_a_false_nominal_positive_gate(self):
        # For ANY observed multiset of n points, a later lookup candidate can
        # improve precisely those points. This fixed census illustrates the
        # missing freshness premise; it is deliberately not an admitted trial.
        n, population = 128, 8192
        observed_ids = tuple(range(n))
        learned_set = frozenset(observed_ids)
        nominal = gain(observe((-1,)*n,(0,)*n,scale=1),beta=F(0),
                       cost=Interval(F(1,8),F(1,8)))
        actual = F(len(learned_set),2*population)-F(1,8)
        self.assertGreater(nominal.lo,0)
        self.assertLess(actual,0)
        RESULTS.append({"kind":"candidate_selected_after_validation_invalid_premise",
            "nominal_lower":str(nominal.lo),"true_population_net_gain":str(actual),
            "statistical_admission":False})

    def test_invalid_grid_or_family_parameters_are_rejected(self):
        arguments = dict(scale=1,magnitude_units=1,proposal=1,delta=F(1,20))
        for left,right in (((),()),((-1,),()),((True,),(-1,)),((-2,),(-1,)),
                           ((F(-1),),(-1,)),([0],[0])):
            with self.assertRaises((ValueError,TypeError)):
                paired_moment_bounds(left,right,**arguments)
        for changed in (dict(scale=0),dict(magnitude_units=0),dict(proposal=0),
                        dict(delta=0.05),dict(delta=F(0)),dict(delta=F(1))):
            with self.assertRaises((ValueError,TypeError)):
                paired_moment_bounds((-1,),(0,),**{**arguments,**changed})
        with self.assertRaises(ValueError):
            rational_radius(1,MAX_SAMPLES+1,F(1,20))
        with self.assertRaises(ValueError):
            mean_square_difference(Interval(F(-1),F(-1)),
                                   Interval(F(-1),F(-1)),F(1))


if __name__ == "__main__":
    program = unittest.main(exit=False,verbosity=2)
    print(json.dumps({"deterministic_counts":COUNTS,"observations":RESULTS,
        "candidate_training_calls":0,"model_calls":0,"natural_samples":0,
        "sampling_coverage_estimated_from_test_run":False},sort_keys=True))
    raise SystemExit(not program.result.wasSuccessful())
