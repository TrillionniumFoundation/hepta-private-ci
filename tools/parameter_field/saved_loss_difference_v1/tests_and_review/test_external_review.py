"""Independent, local mathematical/code review checks; no training or remote work.

Imports the implementation read-only. Reference logs use a longer exact rational
positive-term sum plus its geometric tail, never math.log or mpmath.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, '/workspace/scratch/80a60dcb04f5/implementation')
sys.path.insert(0, '/tmp/pft_80a60dcb04f5')
from saved_loss_difference_v1.meter import MeteredBudget
from saved_loss_difference_v1.bounded_log import prepare_table, unit_log_interval, binary_reduce
from saved_loss_difference_v1.loss import verify_difference
from tools.parameter_field.hierarchical_probability_v1.arithmetic import Refusal
from tools.parameter_field.hierarchical_probability_v1.model import Tree, Model
from tools.parameter_field.hierarchical_probability_v1.statistics import Dataset
from tools.parameter_field.hierarchical_probability_v1.saving import encode, decode


def reference_unit_log(mantissa, terms=80):
    if mantissa == 1:
        return F(0), F(0)
    z = (mantissa-1)/(mantissa+1)
    assert 0 <= z <= F(1,3)
    power, total = z, F(0)
    for n in range(terms):
        total += F(2, 2*n+1)*power
        power *= z*z
    tail = 2*power / ((2*terms+1)*(1-z*z))
    return total, total+tail


def flat_fixture(budget, weights=(F(1),F(1)), old=None, new=None):
    old = old or (F(1,4),F(1,2),F(1,8),F(1,8))
    new = new or (F(1,2),F(1,4),F(1,8),F(1,8))
    tree = Tree.build(((1,2,3,4),(),(),(),()), (F(1,32),None,None,None,None),
                      (None,0,1,2,3), budget)
    parent = Model.build(tree, [[old]], budget)
    candidate = Model.build(tree, [[new]], budget)
    data = Dataset.build(parent, [((F(1),),i,w) for i,w in enumerate(weights)], budget)
    return parent,candidate,data


def verify(parent,candidate,data,budget,**changes):
    params = dict(retention=F(1,2),precision=96,terms=32,maximum_exponent=24,
                  expected_parent=parent.identity,budget=budget)
    params.update(changes)
    return verify_difference(parent,candidate,data,**params)


class ExternalReview(unittest.TestCase):
    def test_horner_exact_reference_and_width(self):
        mantissas = [F(1),F(2),F(3,2),F(17,16),F((1<<20)+1,1<<20),
                     F((1<<21)-1,1<<20),F((1<<220)+1,1<<220)]
        mantissas += [F(12347+(7919*i)%12347,12347) for i in range(1,10)]
        for precision in (4,16,64,96,128):
            budget = MeteredBudget()
            terms = (precision+2)//3
            table = prepare_table(precision,terms,budget)
            for m in mantissas:
                with self.subTest(precision=precision,mantissa=str(m)):
                    lo,hi = unit_log_interval(m,table,budget)
                    reflo,refhi = reference_unit_log(m)
                    self.assertLessEqual(lo,reflo)
                    self.assertLessEqual(refhi,hi)
                    self.assertLessEqual(hi-lo,F(16,1<<precision)+table.tail_exact)
                    self.assertLessEqual(table.tail_exact,F(1,1<<precision))
                    self.assertTrue((lo*(1<<precision)).denominator==1)
                    self.assertTrue((hi*(1<<precision)).denominator==1)

    def test_binary_reduction_powers_and_near_boundaries(self):
        budget=MeteredBudget()
        for exponent in (-24,-1,0,1,24):
            power = F(1<<exponent) if exponent>=0 else F(1,1<<(-exponent))
            got,m = binary_reduce(power,24,budget)
            self.assertEqual((got,m),(exponent,F(1)))
            if exponent > -24:
                got,m = binary_reduce(power*F((1<<80)-1,1<<80),24,budget)
                self.assertEqual(got,exponent-1)
                self.assertTrue(1<=m<2)
            got,m = binary_reduce(power*F((1<<80)+1,1<<80),24,budget)
            self.assertEqual(got,exponent)
            self.assertTrue(1<=m<2)

    def test_ratio_one_exact_zero(self):
        b=MeteredBudget();p,c,d=flat_fixture(b)
        r=verify(p,p,d,b)
        self.assertEqual(r['status'],'exact_zero_change')
        self.assertEqual((r['raw_lower'],r['raw_upper']),(0,0))

    def test_shared_log2_exact_reciprocal_cancellation(self):
        b=MeteredBudget();p,c,d=flat_fixture(b)
        r=verify(p,c,d,b)
        self.assertEqual(r['shared_log2_exponent_mass'],0)
        self.assertEqual(r['sum_weight_absolute_exponents'],2)
        self.assertEqual(r['shared_log2_error_charge'],0)
        self.assertEqual((r['raw_lower'],r['raw_upper']),(0,0))
        self.assertEqual(r['status'],'exact_zero_change')

    def test_noninteger_weights_positive_alpha(self):
        b=MeteredBudget();p,c,d=flat_fixture(b,(F(3,2),F(1,2)))
        r=verify(p,c,d,b);lo,hi=reference_unit_log(F(2))
        self.assertEqual(r['weight'],2)
        self.assertEqual(r['shared_log2_exponent_mass'],1)
        self.assertEqual(r['status'],'certified_saved_loss_decrease')
        self.assertLessEqual(r['raw_lower'],lo);self.assertLessEqual(hi,r['raw_upper'])

    def test_noninteger_weights_negative_alpha_endpoint_swap(self):
        b=MeteredBudget();p,c,d=flat_fixture(b,(F(1,2),F(3,2)))
        r=verify(p,c,d,b);lo,hi=reference_unit_log(F(2))
        self.assertEqual(r['shared_log2_exponent_mass'],-1)
        self.assertEqual(r['status'],'certified_saved_loss_increase')
        self.assertEqual(r['raw_lower'],-r['shared_log2_upper'])
        self.assertEqual(r['raw_upper'],-r['shared_log2_lower'])
        self.assertLessEqual(r['raw_lower'],-hi);self.assertLessEqual(-lo,r['raw_upper'])

    def test_negative_alpha_positive_mantissa_cancellation(self):
        b=MeteredBudget()
        old=(F(1,4),F(1,4),F(1,4),F(1,4))
        new=(F(1,8),F(3,8),F(1,4),F(1,4))
        p,c,d=flat_fixture(b,old=old,new=new)
        r=verify(p,c,d,b)
        a,bound=reference_unit_log(F(3,2));x,y=reference_unit_log(F(2))
        self.assertEqual(r['shared_log2_exponent_mass'],-1)
        self.assertLessEqual(r['raw_lower'],a-y)
        self.assertLessEqual(bound-x,r['raw_upper'])
        self.assertEqual(r['status'],'certified_saved_loss_increase')

    def test_weight_units_exceed_64_bits(self):
        b=MeteredBudget()
        weights=(F((1<<64)-1),F(1,1<<32))
        self.assertGreater((weights[0]*(1<<32)).numerator.bit_length(),64)
        p,c,d=flat_fixture(b,weights)
        r=verify(p,c,d,b)
        self.assertEqual(r['weight'],sum(weights))
        self.assertEqual(r['shared_log2_exponent_mass'],weights[0]-weights[1])
        self.assertEqual(r['status'],'certified_saved_loss_decrease')
        self.assertEqual(r['raw_interval_width'],r['weighted_mantissa_width']+
                         r['shared_log2_error_charge'])

    def test_actual_codec_roundtrip_and_same_budget(self):
        b=MeteredBudget();p,c,d=flat_fixture(b,(F(3,2),F(1,2)))
        initial=b.operations
        pm,pb=encode(p,53,b);cm,cb=encode(c,53,b)
        decoded_parent,decoded_candidate=decode(pm,pb,b),decode(cm,cb,b)
        self.assertGreater(b.operations,initial)
        receipt_before=b.operations
        r=verify(decoded_parent,decoded_candidate,d,b)
        self.assertGreater(b.operations,receipt_before)
        self.assertEqual(r['parent'],p.identity);self.assertEqual(r['candidate'],c.identity)
        self.assertEqual(r['status'],'certified_saved_loss_decrease')

    def test_one_budget_exhaustion_never_resets(self):
        b=MeteredBudget(900);p,c,d=flat_fixture(b)
        observations=[b.operations];successes=0
        for _ in range(10):
            try:
                verify(p,c,d,b,precision=16,terms=6)
                successes+=1;observations.append(b.operations)
            except Refusal as e:
                self.assertIn('budget',str(e));break
        else:self.fail('shared finite budget never exhausted')
        self.assertGreaterEqual(successes,1)
        self.assertTrue(all(a<b for a,b in zip(observations,observations[1:])))
        self.assertEqual(b.operations,b.limit+1)
        self.assertEqual(b.receipt()['arithmetic_operations'],b.operations)
        self.assertGreater(sum(b.auxiliary.values()),0)

    def test_invalid_arithmetic_profiles(self):
        for p,m in ((3,2),(129,43),(96,0),(96,65),(True,1),(96,False)):
            with self.subTest(precision=p,terms=m):
                with self.assertRaises(Refusal):prepare_table(p,m,MeteredBudget())
        for ratio,bound in ((F(0),24),(F(-1),24),(F(2),0),(F(2),257),(F(2),True),
                            (F(1,1<<25),24),(F(1<<25),24)):
            with self.subTest(ratio=ratio,bound=bound):
                with self.assertRaises(Refusal):binary_reduce(ratio,bound,MeteredBudget())

    def test_invalid_integer_primitives(self):
        b=MeteredBudget()
        for call in (lambda:b.integer_divmod(1,0),lambda:b.integer_divmod(-1,3),
                     lambda:b.integer_shift(1,-1),lambda:b.integer_shift(1,4096),
                     lambda:b.integer_bit_length(0)):
            with self.assertRaises(Refusal):call()

    def test_wrong_parent_binding_rejected(self):
        b=MeteredBudget();p,c,d=flat_fixture(b)
        with self.assertRaisesRegex(Refusal,'parent identity'):
            verify(p,c,d,b,expected_parent='0'*64)

    def test_saved_retention_rejected(self):
        b=MeteredBudget()
        p,c,d=flat_fixture(b,new=(F(1,16),F(11,16),F(1,8),F(1,8)))
        with self.assertRaisesRegex(Refusal,'retention'):
            verify(p,c,d,b)

    def test_unseen_subtree_change_rejected(self):
        b=MeteredBudget()
        tree=Tree.build(((1,4),(2,3),(),(),(5,6),(),()),
                        (F(1,16),F(1,16),None,None,F(1,16),None,None),
                        (None,None,0,1,None,2,3),b)
        p=Model.build(tree,[[(F(1,2),F(1,2))]*3],b)
        c=Model.build(tree,[[(F(1,2),F(1,2)),(F(1,2),F(1,2)),(F(3,4),F(1,4))]],b)
        d=Dataset.build(p,[((F(1),),0,F(1))],b)
        with self.assertRaisesRegex(Refusal,'unseen subtree'):
            verify(p,c,d,b)

    def test_zero_weight_status_and_protection(self):
        b=MeteredBudget();p,c,d=flat_fixture(b,(F(0),F(0)))
        r=verify(p,p,d,b)
        self.assertEqual(r['status'],'zero_weight_no_op')
        with self.assertRaisesRegex(Refusal,'unseen subtree'):
            verify(p,c,d,b)


if __name__=='__main__':
    unittest.main(verbosity=2)
