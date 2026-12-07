import copy
from fractions import Fraction
import unittest
from exact_relation import Q, check, trunc_div
from map_qwen_features import quantize
import math

def fixture():
    source = {"input_width":1,"action_width":2,"ridge":2.0,
        "parent_action_weights_q24":[0,0],"parent_action_bias_q24":[0,0],
        "train":[{"features_q24":[-Q],"action":0}, {"features_q24":[Q],"action":1}],
        "validation":[{"features_q24":[0],"action":1}]}
    parent = {"input_width":1,"action_width":2,"generation":1,"cell_id":"c",
        "encoder_digest":[1]*32,"weights_q24":[0,0,0,0],"bias_q24":[0,0,0,Q//2],
        "abstain_threshold_q24":Q}
    candidate = copy.deepcopy(parent);candidate.update(generation=2,
        weights_q24=[-Q//4,Q//4,0,0],bias_q24=[Q//4,Q//4,0,Q//2])
    native = {"parent_train":[[0,0],[0,0]],"parent_validation":[[0,0]],
        "candidate_train":[[Q//2,0],[0,Q//2]],"candidate_validation":[[Q//4,Q//4]]}
    return source,parent,candidate,native

def rational(item):
    return Fraction(int(item["numerator"]),int(item["denominator"]))

class ExactRelationTests(unittest.TestCase):
    def test_orthogonal_design_has_exact_known_minimum(self):
        result = check(*fixture())
        self.assertEqual(rational(result["objective"]),Fraction(1))
        self.assertEqual(rational(result["parent_objective"]),Fraction(2))
        self.assertEqual(rational(result["objective_gap_upper_bound"]),Fraction(0))

    def test_one_quantum_perturbation_has_known_gap_and_conservative_bound(self):
        source,parent,candidate,native = fixture()
        candidate["weights_q24"][0] += 1
        native["candidate_train"][0][0] -= 1
        native["candidate_train"][1][0] += 1
        result = check(source,parent,candidate,native)
        self.assertEqual(rational(result["objective"]),1+Fraction(4,Q*Q))
        self.assertEqual(rational(result["objective_gap_upper_bound"]),Fraction(8,Q*Q))

    def test_integer_output_tampering_is_rejected(self):
        source,parent,candidate,native=fixture();native["candidate_validation"][0][0]+=1
        with self.assertRaises(AssertionError): check(source,parent,candidate,native)

    def test_parent_binding_and_frozen_channels_are_checked(self):
        source,parent,candidate,native=fixture();source["parent_action_weights_q24"][0]=1
        with self.assertRaises(AssertionError): check(source,parent,candidate,native)
        source,parent,candidate,native=fixture();candidate["bias_q24"][-1]+=1
        with self.assertRaises(AssertionError): check(source,parent,candidate,native)

    def test_standalone_readback_never_silently_becomes_a_successor(self):
        source,parent,candidate,native=fixture();candidate['generation']=parent['generation']
        with self.assertRaises(AssertionError):check(source,parent,candidate,native)
        result=check(source,parent,candidate,native,artifact_relation='standalone_parameter_readback')
        self.assertFalse(result['model_update_lineage_verified'])
        self.assertEqual(rational(result['objective_gap_upper_bound']),0)
        with self.assertRaises(AssertionError):
            check(source,parent,candidate,native,artifact_relation='unrecognized')

    def test_boolean_label_and_output_are_not_integers(self):
        source,parent,candidate,native=fixture();source["train"][0]["action"]=False
        with self.assertRaises(AssertionError): check(source,parent,candidate,native)
        source,parent,candidate,native=fixture();native["parent_train"][0][0]=False
        with self.assertRaises(AssertionError): check(source,parent,candidate,native)

    def test_output_range_and_negative_uncertainty_are_refusals(self):
        source,parent,candidate,native=fixture()
        source["train"][0]["features_q24"][0]=8*Q
        source["parent_action_weights_q24"][0]=8*Q;parent["weights_q24"][0]=8*Q
        with self.assertRaisesRegex(AssertionError,"output range"):
            check(source,parent,candidate,native)
        source,parent,candidate,native=fixture()
        parent["bias_q24"][-1]=-Q;candidate["bias_q24"][-1]=-Q
        with self.assertRaisesRegex(AssertionError,"negative uncertainty"):
            check(source,parent,candidate,native)

    def test_signed_truncation_matches_native_not_python_floor(self):
        self.assertEqual(trunc_div(-Q+1,Q),0)
        self.assertEqual(trunc_div(-Q-1,Q),-1)
        self.assertNotEqual(trunc_div(-Q+1,Q),(-Q+1)//Q)

    def test_quantization_is_exact_at_and_beside_half_ties(self):
        half=0.5/Q
        self.assertEqual([quantize(x) for x in [half,-half,1.5/Q,-1.5/Q]],[1,-1,2,-2])
        self.assertEqual(quantize(math.nextafter(half,0.0)),0)
        self.assertEqual(quantize(math.nextafter(half,math.inf)),1)

if __name__ == "__main__": unittest.main()
