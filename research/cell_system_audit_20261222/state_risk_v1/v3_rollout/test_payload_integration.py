"""Payload-provenance integration checked against independent exact worlds."""
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import time
import unittest

from v3_rollout.finite_rollout import LAMBDA
from v3_rollout.payload_integration import conditional_path_Q
from v3_rollout.test_finite_rollout import independent_cost, independent_step


def old_moments(belief):
    return tuple(tuple(sum(probability * (int(memory[2 * slot]) if component == 0 else
                    memory[2 * slot] * memory[2 * slot + 1] ** component)
                    for memory, probability in belief) for component in range(3)) for slot in range(2))


def independent_payload_enumeration(belief, own, current, events, actions, payload_law, discount=F(1)):
    result = [F(0)] * 3
    for first_action in range(3):
        for target, initial_probability in belief:
            current_cost = independent_cost(own, target, first_action, current)
            after = independent_step(own, first_action, current)
            for future in product(payload_law, repeat=len(events)):
                weight, cost, actual, ideal = initial_probability, current_cost, after, target
                for t, (event, action, (payload, probability)) in enumerate(zip(events, actions, future)):
                    weight *= probability
                    ideal = independent_step(ideal, event, payload)
                    cost += discount ** (t + 1) * independent_cost(actual, ideal, action, payload)
                    actual = independent_step(actual, action, payload)
                result[first_action] += weight * cost
    return tuple(result)


class PayloadIntegrationChecks(unittest.TestCase):
    def test_shared_payload_provenance_matches_full_worlds(self):
        belief = [((0, 0, 0, 0), F(1, 4)), ((1, 1, 1, -1), F(1, 2)), ((1, -1, 1, 0), F(1, 4))]
        laws = [((-1, F(1, 3)), (0, F(1, 3)), (1, F(1, 3))),
                ((-1, F(1, 4)), (0, F(1, 4)), (1, F(1, 2))),
                ((-1, F(2049, 12288)), (0, F(4095, 6144)), (1, F(2049, 12288)))]
        paths = [((0, 1, 0), (1, 0, 1)), ((1, 1, 2), (1, 2, 1)),
                 ((2, 1, 0), (0, 1, 2)), ((0, 0, 0), (0, 0, 0))]
        for law, (events, actions), own in product(laws, paths, ((0, 0, 0, 0), (1, -1, 1, 1))):
            mean, second = sum(x * p for x, p in law), sum(x * x * p for x, p in law)
            actual = conditional_path_Q(old_moments(belief), own, F(-1), events, actions, mean, second, F(9, 10))
            expected = independent_payload_enumeration(belief, own, F(-1), events, actions, law, F(9, 10))
            self.assertEqual(actual, expected)

    def test_original_all_4097_payload_codes_match_two_moments(self):
        original_law = tuple((F(code, 2048), F(1, 4097)) for code in range(-2048, 2049))
        self.assertEqual(sum(x * p for x, p in original_law), 0)
        self.assertEqual(sum(x * x * p for x, p in original_law), F(2049, 6144))
        belief = [((0, 0, 0, 0), F(1, 3)), ((1, 1, 1, -1), F(2, 3))]
        for events, actions in [((1,), (1,)), ((0,), (1,)), ((1,), (0,))]:
            actual = conditional_path_Q(old_moments(belief), (1, -1, 1, 1), F(-1), events, actions)
            expected = independent_payload_enumeration(belief, (1, -1, 1, 1), F(-1), events, actions, original_law)
            self.assertEqual(actual, expected)

    def test_two_time_same_source_and_independent_cross_terms(self):
        mean = sum(F(code, 2048 * 4097) for code in range(-2048, 2049))
        second = sum(F(code * code, 2048 ** 2 * 4097) for code in range(-2048, 2049))
        self.assertEqual(mean * mean, 0)  # product of independent original draws
        self.assertEqual(second, F(2049, 6144))  # same source must retain its variance
        empty = ((F(0),) * 3,) * 2
        different = conditional_path_Q(empty, (0, 0, 0, 0), F(0), (1, 0), (0, 1))
        same = conditional_path_Q(empty, (0, 0, 0, 0), F(0), (1, 0), (1, 0))
        expected_different = 2 * (second + 1) / 10 + 4 * second / 10 + LAMBDA * F(9, 5)
        expected_same = LAMBDA * F(9, 5)
        self.assertEqual(different[0], expected_different)
        self.assertEqual(same[0], expected_same)


if __name__ == "__main__":
    start, cpu = time.perf_counter(), time.process_time()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(PayloadIntegrationChecks))
    report = {"schema": "hepta-exact-payload-integration-v3", "tests_run": result.testsRun,
              "failures": len(result.failures), "errors": len(result.errors),
              "three_step_combinations": 24, "full_4097_code_combinations": 3,
              "payload_second_moment": "2049/6144", "two_time_cross_terms_checked": True,
              "scientific_E_runs": 0, "actual_native_calls": 0,
              "wall_seconds": time.perf_counter() - start, "cpu_seconds": time.process_time() - cpu}
    Path("v3_rollout/payload_qualification_result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if result.wasSuccessful() else 1)
