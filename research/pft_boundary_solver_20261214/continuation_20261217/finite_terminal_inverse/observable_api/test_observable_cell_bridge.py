"""Independent path enumeration and admission tests for observable_bridge."""
from collections import defaultdict
from fractions import Fraction as F
import hashlib
from itertools import product
import json
import unittest

from observable_cell_bridge import observable_bridge, UnreachableOutputSupport

OBSERVATIONS = {}


def kernels_fixture():
    return (
        ((F(1,2),F(1,4),F(1,4),F(0)),
         (F(0),F(1,2),F(1,4),F(1,4)),
         (F(1,5),F(1,5),F(2,5),F(1,5)),
         (F(1,3),F(0),F(1,3),F(1,3))),
        ((F(1,4),F(1,4),F(1,4),F(1,4)),
         (F(1,2),F(0),F(1,4),F(1,4)),
         (F(0),F(1,3),F(1,3),F(1,3)),
         (F(2,5),F(1,5),F(1,5),F(1,5))),
        ((F(1,3),F(1,3),F(0),F(1,3)),
         (F(1,4),F(1,4),F(1,2),F(0)),
         (F(1,5),F(2,5),F(1,5),F(1,5)),
         (F(1,2),F(0),F(1,4),F(1,4))),
    )


def enumerate_paths(kernels, initial, n):
    """Independent oracle: multiply every whole path, never propagate a marginal."""
    result = {}
    for tail in product(range(n), repeat=len(kernels)):
        path = (initial,) + tail
        weight = F(1)
        for t, kernel in enumerate(kernels):
            weight *= kernel[path[t]][path[t+1]]
        result[path] = weight
    return result


def group_log_terms(terms):
    grouped = defaultdict(F)
    for weight, ratio in terms:
        if weight:
            if ratio <= 0:
                raise AssertionError("positive KL weight needs a positive ratio")
            if ratio != 1:
                grouped[ratio] += weight
    return {ratio: weight for ratio, weight in grouped.items() if weight}


def terminal_mass(paths, n):
    return tuple(sum((weight for path, weight in paths.items() if path[-1] == state), F(0))
                 for state in range(n))


def output_mass(paths, labels, m):
    return tuple(sum((weight for path, weight in paths.items()
                      if labels[path[-1]] == output), F(0)) for output in range(m))


def encode_terms(terms):
    return [{"ratio":str(ratio),"weight":str(weight)}
            for ratio, weight in sorted(terms.items())]


class ObservableBridgeTests(unittest.TestCase):
    def test_full_paths_output_distribution_and_exact_KL(self):
        kernels = kernels_fixture()
        labels = (0,1,1,2)
        target = (F(1,4),F(1,2),F(1,4))
        answer = observable_bridge(kernels, 2, labels, target, "four-cell fixture v1")
        reference = enumerate_paths(kernels, 2, 4)
        controlled = enumerate_paths(answer.terminal_bridge.controlled_kernels, 2, 4)
        p = output_mass(reference, labels, 3)
        self.assertEqual(sum(reference.values()), 1)
        self.assertEqual(sum(controlled.values()), 1)
        self.assertEqual(answer.reference_output_distribution, p)
        for path, mass in reference.items():
            y = labels[path[-1]]
            self.assertEqual(controlled[path], mass * target[y] / p[y])
        self.assertEqual(output_mass(controlled, labels, 3), target)
        self.assertEqual(terminal_mass(controlled, 4),
                         answer.terminal_bridge.target_distribution)
        path_terms = group_log_terms((q, q/reference[path])
                                    for path, q in controlled.items() if q)
        output_terms = group_log_terms((target[y], target[y]/p[y]) for y in range(3))
        self.assertEqual(path_terms, output_terms)
        self.assertEqual(group_log_terms(answer.terminal_bridge.kl_terms), output_terms)
        self.assertEqual(group_log_terms((w,r) for _,w,r in answer.output_kl_terms),
                         output_terms)
        OBSERVATIONS["full_path_oracle"] = {
            "total_paths":len(reference),
            "positive_reference_paths":sum(weight > 0 for weight in reference.values()),
            "reference_output":list(map(str,p)), "requested_output":list(map(str,target)),
            "attained_output":list(map(str,output_mass(controlled, labels, 3))),
            "exact_grouped_log_terms":encode_terms(path_terms),
            "input_sha256":answer.as_dict()["input_sha256"],
            "all_path_likelihoods_match_independent_output_tilt":True,
        }

    def test_hard_output_keeps_two_parameter_states(self):
        row = (F(1,10),F(2,10),F(3,10),F(4,10))
        answer = observable_bridge((tuple(row for _ in range(4)),), 0,
                                   (0,1,1,0), (0,1), "hard-event cells")
        self.assertEqual(answer.terminal_bridge.target_distribution,(F(0),F(2,5),F(3,5),F(0)))
        self.assertEqual(answer.surviving_parameter_state_support,(1,2))
        self.assertEqual(answer.output_kl_terms,((1,F(1),F(2)),))
        record = answer.as_dict()
        self.assertTrue(record["multiple_parameter_states_survive"])
        self.assertFalse(record["historical_model_weights_recovered"])
        self.assertEqual(record["model_calls"],0)
        OBSERVATIONS["hard_output"] = {
            "surviving_parameter_state_support":list(answer.surviving_parameter_state_support),
            "terminal_distribution":list(map(str,answer.terminal_bridge.target_distribution)),
            "minimum_path_KL_expression":"log(2)",
            "historical_model_weights_recovered":False,
        }

    def test_zero_reference_and_zero_target_outputs(self):
        kernel = (((1,0,0),(0,1,0),(0,0,1)),)
        answer = observable_bridge(kernel,0,(0,1,2),(1,0,0),"identity cells")
        self.assertEqual(answer.reference_output_distribution,(F(1),F(0),F(0)))
        self.assertEqual(answer.output_likelihood_ratio,(F(1),F(0),F(0)))
        self.assertEqual(answer.terminal_bridge.target_distribution,(F(1),F(0),F(0)))
        self.assertEqual(answer.surviving_parameter_state_support,(0,))

    def test_unreachable_positive_output_rejected(self):
        with self.assertRaises(UnreachableOutputSupport):
            observable_bridge((((1,0,0),(0,1,0),(0,0,1)),),0,(0,0,1),(0,1),"identity cells")

    def test_sparse_output_indices_infer_max_plus_one(self):
        kernel = (((F(1,2),F(1,2)),(F(1,2),F(1,2))),)
        answer = observable_bridge(kernel,0,(0,2),(F(1,4),0,F(3,4)),"gap-label cells")
        self.assertEqual(answer.reference_output_distribution,(F(1,2),F(0),F(1,2)))
        self.assertEqual(answer.terminal_bridge.target_distribution,(F(1,4),F(3,4)))
        self.assertEqual(answer.as_dict()["output_count"],3)
        with self.assertRaises(UnreachableOutputSupport):
            observable_bridge(kernel,0,(0,2),(0,1,0),"gap-label cells")
        with self.assertRaises(ValueError):
            observable_bridge(kernel,0,(0,2),(F(1,2),F(1,2)),"gap-label cells")

    def test_zero_horizon_fixed_initial_only(self):
        answer = observable_bridge((),2,(0,1,1,2),(0,1,0),"zero horizon")
        self.assertEqual(answer.terminal_bridge.target_distribution,(F(0),F(0),F(1),F(0)))
        self.assertEqual(answer.terminal_bridge.controlled_kernels,())
        self.assertEqual(answer.output_kl_terms,((1,F(1),F(1)),))
        with self.assertRaises(UnreachableOutputSupport):
            observable_bridge((),2,(0,1,1,2),(1,0,0),"zero horizon")

    def test_state_permutation_equivariance(self):
        kernels = kernels_fixture()
        labels = (0,1,1,2)
        target = (F(1,4),F(1,2),F(1,4))
        answer = observable_bridge(kernels,2,labels,target,"state coordinates")
        perm = (2,0,3,1)  # New index -> original index.
        permuted = tuple(tuple(tuple(k[p][q] for q in perm) for p in perm) for k in kernels)
        other = observable_bridge(permuted,perm.index(2),tuple(labels[p] for p in perm),
                                  target,"state coordinates")
        self.assertEqual(other.reference_output_distribution,answer.reference_output_distribution)
        self.assertEqual(other.terminal_bridge.target_distribution,
                         tuple(answer.terminal_bridge.target_distribution[p] for p in perm))
        self.assertEqual(other.terminal_bridge.controlled_kernels,
                         tuple(tuple(tuple(k[p][q] for q in perm) for p in perm)
                               for k in answer.terminal_bridge.controlled_kernels))
        self.assertNotEqual(other.as_dict()["input_sha256"],answer.as_dict()["input_sha256"])

    def test_output_permutation_same_state_law_binds_full_mapping(self):
        kernels = kernels_fixture()
        labels = (0,1,1,2)
        target = (F(1,4),F(1,2),F(1,4))
        answer = observable_bridge(kernels,2,labels,target,"output coordinates")
        relabel = (2,0,1)  # Original output -> new output.
        new_target = tuple(target[relabel.index(y)] for y in range(3))
        other = observable_bridge(kernels,2,tuple(relabel[y] for y in labels),
                                  new_target,"output coordinates")
        self.assertEqual(other.terminal_bridge.target_distribution,answer.terminal_bridge.target_distribution)
        self.assertEqual(other.terminal_bridge.controlled_kernels,answer.terminal_bridge.controlled_kernels)
        self.assertEqual(other.as_dict()["terminal_bridge"]["input_sha256"],
                         answer.as_dict()["terminal_bridge"]["input_sha256"])
        self.assertNotEqual(other.as_dict()["input_sha256"],answer.as_dict()["input_sha256"])
        OBSERVATIONS["observable_snapshot_binding"] = {
            "same_terminal_bridge_input":True,
            "different_output_mapping_has_different_observable_input_sha256":True,
            "before":answer.as_dict()["input_sha256"],
            "after_output_permutation":other.as_dict()["input_sha256"],
        }

    def test_coordinate_contract_and_target_bound(self):
        kernels = kernels_fixture()
        first = observable_bridge(kernels,2,(0,1,1,2),(F(1,4),F(1,2),F(1,4)),"coords A")
        second = observable_bridge(kernels,2,(0,1,1,2),(F(1,4),F(1,2),F(1,4)),"coords B")
        third = observable_bridge(kernels,2,(0,1,1,2),(F(1,3),F(1,3),F(1,3)),"coords A")
        fingerprints = {answer.as_dict()["input_sha256"] for answer in (first,second,third)}
        self.assertEqual(len(fingerprints),3)
        record = first.as_dict()
        canonical = json.dumps(record["input"],sort_keys=True,separators=(",",":"),
                               ensure_ascii=False).encode()
        self.assertEqual(record["input_sha256"],hashlib.sha256(canonical).hexdigest())
        self.assertEqual(record["input"]["state_output_labels"],[0,1,1,2])

    def test_snapshot_is_immune_to_caller_mutation(self):
        kernels = [[[F(1,2),F(1,2)],[F(1,2),F(1,2)]]]
        labels = [0,1]
        target = [F(1,3),F(2,3)]
        answer = observable_bridge(kernels,0,labels,target,"mutable arguments")
        before = answer.as_dict()
        kernels[0][0][:] = [1,0]; labels[:] = [0,0]; target[:] = [1,0]
        self.assertEqual(answer.as_dict(),before)

    def test_malformed_labels_rejected(self):
        for labels in ((),(0,True),(0,-1),(0,1.0),(0,F(1)),("0",1),None):
            with self.subTest(labels=labels), self.assertRaises(ValueError):
                observable_bridge((),0,labels,(1,0),"invalid labels")

    def test_inexact_or_invalid_target_probabilities_rejected(self):
        for target in ((0.5,0.5),(True,0),(F(-1),F(2)),(F(1,3),F(1,3)),(1,),(),None):
            with self.subTest(target=target), self.assertRaises(ValueError):
                observable_bridge((((F(1,2),F(1,2)),(F(1,2),F(1,2))),),0,
                                  (0,1),target,"invalid probabilities")

    def test_invalid_initial_state_and_coordinate_contract_rejected(self):
        for initial in (True,-1,2,F(0),0.0,None):
            with self.subTest(initial=initial), self.assertRaises(ValueError):
                observable_bridge((),initial,(0,1),(1,0),"invalid initial")
        for contract in (""," \n",None,42):
            with self.subTest(contract=contract), self.assertRaises(ValueError):
                observable_bridge((),0,(0,1),(1,0),contract)

    def test_invalid_reference_kernels_rejected(self):
        invalid = (
            (((F(1,2),F(1,2)),),),
            (((1,0),(1,0),(1,0)),),
            (((0.5,0.5),(1,0)),),
            (((True,0),(1,0)),),
            (((F(-1),F(2)),(1,0)),),
            (((F(1,3),F(1,3)),(1,0)),),
            (((1,0,0),(1,0,0)),),
            (None,), None,
        )
        for kernels in invalid:
            with self.subTest(kernels=kernels), self.assertRaises(ValueError):
                observable_bridge(kernels,0,(0,1),(1,0),"invalid kernel")

    def test_single_state_single_output(self):
        answer = observable_bridge((((1,),),((1,),)),0,(0,),(1,),"one cell")
        self.assertEqual(answer.terminal_bridge.target_distribution,(F(1),))
        self.assertEqual(answer.surviving_parameter_state_support,(0,))
        self.assertEqual(answer.reference_output_distribution,(F(1),))
        self.assertFalse(answer.as_dict()["multiple_parameter_states_survive"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

