"""Exact arithmetic/interval controls; no model, tensor library or new task N."""
from fractions import Fraction as F
import unittest
from unittest.mock import patch
import contract as c

BUDGET=F(1,1000)


class TrustControls(unittest.TestCase):
    def test_constant_and_common_gauge_shift(self):
        p=(F(1,4),F(3,4));d=(F(-2),F(1))
        self.assertEqual(c.kl_interval(p,(17,17)),(F(0),F(0)))
        self.assertEqual(c.kl_interval(p,d,F(3,7)),c.kl_interval(p,tuple(x+123 for x in d),F(3,7)))
        self.assertEqual(c.range_gate(d,BUDGET),c.range_gate(tuple(x+123 for x in d),BUDGET))

    def test_complete_partition_equals_full_vocabulary(self):
        p=(F(1,10),F(2,10),F(3,10),F(4,10));groups=((0,1),(2,),(3,));delta=(2,-1,0)
        mass=c.aggregate_partition(p,groups);expanded=c.expand_partition(groups,delta,4)
        self.assertEqual(mass,(F(3,10),F(3,10),F(4,10)))
        self.assertEqual(c.kl_interval(p,expanded,F(2,5)),c.kl_interval(mass,delta,F(2,5)))

    def test_missing_background_or_overlap_is_rejected(self):
        for groups in (((0,),),((0,1),(1,))):
            with self.assertRaisesRegex(ValueError,'COMPLETE_VOCABULARY_PARTITION'):
                c.aggregate_partition((F(1,2),F(1,2)),groups)
        # Dropping the unchanged token and renormalizing would falsely say zero.
        self.assertEqual(c.kl_interval((1,),(2,)),(F(0),F(0)))
        lower,upper=c.kl_interval((F(1,2),F(1,2)),(2,0))
        self.assertGreater(lower,F(43,100));self.assertLess(upper,F(44,100))

    def test_range_variance_bound_and_locally_sharp_constant(self):
        p=(F(1,6),F(1,3),F(1,2));d=(-2,0,3)
        lower,upper=c.kl_interval(p,d)
        self.assertGreater(lower,0);self.assertLessEqual(upper,F(25,8))
        # Equal endpoint masses attain the second-order constant 1/8.
        bound=F(1,80000)
        lo,hi=c.kl_interval((F(1,2),F(1,2)),(F(-1,200),F(1,200)))
        self.assertGreater(lo,F(999,1000)*bound);self.assertLessEqual(hi,bound)

    def test_dyadic_range_certificate_and_logodds_tradeoff(self):
        gate=c.range_gate((0,2),BUDGET)
        self.assertLessEqual(gate['KL_upper_bound'],BUDGET)
        self.assertLessEqual(gate['applied_range']**2,8*BUDGET)
        self.assertLess(gate['applied_range'],F(9,100))
        next_eta=gate['eta']+F(1,1<<20)
        self.assertGreater(next_eta**2*4/8,BUDGET)
        self.assertLess(gate['eta'],1) # Full +2 logodds cannot pass this sufficient gate.
        self.assertTrue(gate['sufficient_not_necessary'])

    def test_monotone_radial_projection_has_certified_bracket(self):
        p=(F(1,2),F(1,2));d=(0,2)
        gate=c.radial_kl_gate(p,d,BUDGET)
        lo,hi=gate['root_bracket']
        self.assertEqual(gate['eta'],lo)
        self.assertLessEqual(hi-lo,F(1,1<<20))
        self.assertLessEqual(gate['KL_certificate'][1],BUDGET)
        self.assertGreater(c.kl_interval(p,d,hi)[0],BUDGET)
        self.assertGreaterEqual(lo,c.range_gate(d,BUDGET)['eta'])
        self.assertEqual(c.radial_kl_gate(p,d,0)['eta'],0)

    def test_rare_mass_allows_two_nats_under_small_exact_kl(self):
        p=(F(999999999,10**9),F(1,10**9));d=(0,2)
        gate=c.radial_kl_gate(p,d,BUDGET)
        self.assertEqual(gate['eta'],1)
        self.assertLess(gate['KL_certificate'][1],F(1,10**8))
        self.assertEqual(gate['eta']*(d[1]-d[0]),2)
        self.assertLess(c.range_gate(d,BUDGET)['eta'],1)

    def test_small_kl_can_change_nearly_tied_argmax(self):
        p=(F(499,1000),F(501,1000));d=(F(1,100),F(0))
        self.assertGreater(p[1],p[0])
        _,exp_upper=c.exp_nonpositive_interval(F(-1,100))
        self.assertGreater(p[0],p[1]*exp_upper) # q0>q1 is rigorously certified.
        self.assertLess(c.kl_interval(p,d)[1],BUDGET)

    def test_ordered_argmax_strict_and_closed_tie_edges(self):
        strict=c.argmax_gate((0,1),(1,0))
        self.assertEqual(strict['eta'],1-F(1,1<<20))
        self.assertFalse(strict['constraints'][0]['equality_allowed'])
        closed=c.argmax_gate((1,0),(0,1))
        self.assertEqual(closed['eta'],1)
        self.assertTrue(closed['constraints'][0]['equality_allowed'])
        self.assertEqual(c.argmax_gate((0,0),(0,1))['eta'],0)

    def test_preserving_wrong_parent_winner_cannot_repair_target(self):
        logits=(0,1);delta=(2,0);target=0
        self.assertEqual(c.ordered_argmax([z+d for z,d in zip(logits,delta)]),target)
        gate=c.argmax_gate(logits,delta)
        self.assertEqual(c.ordered_argmax([F(z)+gate['eta']*d for z,d in zip(logits,delta)]),1)
        self.assertLess(gate['eta'],F(1,2))

    def test_invalid_probabilities_and_inexact_float_inputs_rejected(self):
        for p in ((F(1,2),F(1,4)),(F(-1),F(2))):
            with self.assertRaisesRegex(ValueError,'PROBABILITY_SIMPLEX'):c.kl_interval(p,(0,1))
        with self.assertRaisesRegex(ValueError,'EXACT_RATIONAL'):c.kl_interval((0.5,0.5),(0,1))
        with self.assertRaisesRegex(ValueError,'ETA_DOMAIN'):c.kl_interval((F(1,2),F(1,2)),(0,1),2)

    def test_unresolved_interval_returns_safe_lower_not_fake_projection(self):
        with patch.object(c,'kl_interval',return_value=(BUDGET/2,3*BUDGET/2)):
            gate=c.radial_kl_gate((F(1,2),F(1,2)),(0,2),BUDGET)
        self.assertEqual(gate['eta'],0)
        self.assertEqual(gate['root_bracket'],(F(0),F(1)))
        self.assertEqual(gate['KL_certificate'],(F(0),F(0)))
        self.assertIn('unresolved',gate['status'])


if __name__=='__main__':unittest.main(verbosity=2)
