"""Regression checks independent of the main dense forward."""
from itertools import product
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate
import policy
import verify
from stem import step


def software_kernel(q,b,a,layer,tick):
    return step(q,b,a)


class TestRisk(unittest.TestCase):
    def test_all_eight_event_prefixes(self):
        y=np.array(list(product([0,1],repeat=8)),np.int32)
        native, single, _ = policy.native_filter(y,software_kernel)
        reference = policy.oracle(y)
        self.assertLess(np.max(abs(native-reference)),2e-5)
        self.assertTrue(np.all((native>0)&(native<1)))
        self.assertTrue(np.all((single>0)&(single<1)))
        for t in range(8):
            unique, indices, mapping = np.unique(y[:,:t+1],axis=0,return_index=True,
                                                return_inverse=True)
            np.testing.assert_array_equal(native[:,t], native[indices[mapping.ravel()],t])

    def test_q24_bounds_and_fixed_priors(self):
        q, _ = policy.physical_coefficients()
        db,g,rb,da,ra = q
        self.assertTrue(np.all(np.stack(q) >= 0))
        self.assertTrue(np.all(db+g+rb <= 2**24))
        self.assertTrue(np.all(da+ra <= 2**24))
        self.assertTrue(np.all(da == 3*2**22))
        self.assertAlmostEqual(policy.MODES[:,0].sum(),1.)

    def test_order_and_cost_ties(self):
        p = np.array([[1/6,1/6,.5,.5]])
        y = np.array([[1,0,0,1]],np.int32)
        result=evaluate.scores([{'repo':'r','y':[0]*12}], y,
                               {'burst':p},['r'])['methods']['burst']
        self.assertEqual(result['costs']['5']['fp'],2)
        self.assertEqual(result['costs']['5']['fn'],0)
        self.assertEqual(result['costs']['1']['fp'],1)
        self.assertEqual(result['costs']['1']['fn'],1)

    def test_repository_sign_test(self):
        d=evaluate.differences(np.array([-1.]*11+[1.]))
        self.assertEqual(d['sign_p'],26/4096)
        same=evaluate.differences(np.array([0.,0.]))
        self.assertEqual(same['sign_p'],1.)

    def test_input_overlap(self):
        evaluate.check_inputs()
        rows,audit=evaluate.source()
        self.assertEqual(len(rows),40)
        self.assertEqual(audit['raw_overlap'],{'panel':0,'reserve':7})
        for field in ('common_ids','common_flows','common_repos'):
            self.assertFalse(audit[field])

    def test_independent_arithmetic(self):
        receipt=verify.audit(evaluate.HERE/'results')
        self.assertEqual(receipt['scored'],2918)
        self.assertEqual(receipt['decision_count_checks'],78)


if __name__=='__main__':
    unittest.main()
