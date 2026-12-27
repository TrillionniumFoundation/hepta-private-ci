"""Independent world-path enumeration and policy-improvement qualifications."""
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import time
import unittest

from v3_rollout.finite_rollout import (ExactRollout, LAMBDA, freeze_belief,
                                     interval_gate, standard_model)


def independent_step(memory, action, payload):
    if action == 0:
        return memory
    if action == 2:
        return 0, 0, 0, 0
    first = memory[1] if memory[0] else payload
    return 1, first, 1, payload


def independent_cost(actual_before, target_after, action, payload):
    own = independent_step(actual_before, action, payload)
    numeric = (own[0] * own[1] - target_after[0] * target_after[1]) ** 2
    numeric += (own[2] * own[3] - target_after[2] * target_after[3]) ** 2
    valid = int(own[0] != target_after[0]) + int(own[2] != target_after[2])
    calls = 2 if action == 0 else 4 if action == 2 else 4 + int(not actual_before[0])
    return F(numeric + valid, 10) + F(167772 * calls, (1 << 24) * 5)


def independent_map_sequence(model, initial_belief, observations):
    weights = [sum(p for latent, p in initial_belief if latent[0] == z)
               for z in range(len(model.event_prior))]
    actions = []
    for observation in observations:
        per_component = [[weights[z] * model.event_prior[z][e] * model.emission[z][e][observation]
                          for e in range(3)] for z in range(len(weights))]
        event_mass = [sum(row[e] for row in per_component) for e in range(3)]
        actions.append(max(range(3), key=lambda e: event_mass[e]))
        evidence = sum(event_mass)
        weights = [sum(row) / evidence for row in per_component]
    return actions


def independent_world_value(model, initial_belief, own_initial, horizon):
    total = F(0)
    observations_and_actions = [(observations, independent_map_sequence(model, initial_belief, observations))
                                for observations in product(range(3), repeat=horizon)]
    for latent, initial_probability in initial_belief:
        component, initial_target = latent[0], latent[1:]
        for events in product(range(3), repeat=horizon):
            for observations, actions in observations_and_actions:
                event_weight = initial_probability
                for event, observation in zip(events, observations):
                    event_weight *= model.event_prior[component][event] * model.emission[component][event][observation]
                if not event_weight:
                    continue
                for payloads in product(model.payload_law, repeat=horizon):
                    weight, cost, own, target = event_weight, F(0), own_initial, initial_target
                    for t, (event, action, (payload, payload_probability)) in enumerate(zip(events, actions, payloads)):
                        weight *= payload_probability
                        target = independent_step(target, event, payload)
                        cost += model.discount ** t * independent_cost(own, target, action, payload)
                        own = independent_step(own, action, payload)
                    total += weight * cost
    return total


def counterexamples():
    belief = freeze_belief([((0, 1, 1, 1, -1), F(1))])
    own, payload = (1, -1, 1, -1), -1
    result = {}
    for noisy in (False, True):
        engine = ExactRollout(standard_model(noisy=noisy))
        current = [engine.current_cost(belief, own, payload, a) for a in range(3)]
        future = [engine.q_post(belief, own, payload, a, 2) for a in range(3)]
        result["noisy_MAP_continuation" if noisy else "perfect_observation_diagnostic"] = {
            "ideal_memory": [1, 1, 1, -1], "actual_memory": list(own), "current_payload": payload,
            "current_cost_exact": [str(v) for v in current], "current_cost": [float(v) for v in current],
            "two_step_Qb_exact": [str(v) for v in future], "two_step_Qb": [float(v) for v in future],
            "myopic_action": min(range(3), key=lambda a: current[a]),
            "rollout_action": min(range(3), key=lambda a: future[a]),
            "R_minus_H_exact": str(future[2] - future[0]), "R_minus_H": float(future[2] - future[0]),
            "future_payload_law": {"-1": "1/3", "0": "1/3", "1": "1/3"},
            "scope": "one exact finite-model state; not continuous-task performance evidence"}
    return result


class FiniteRolloutChecks(unittest.TestCase):
    def test_exact_belief_DP_matches_independent_world_paths(self):
        cases = [
            (standard_model(noisy=False), freeze_belief([((0, 1, 1, 1, -1), F(1))])),
            (standard_model(noisy=True), freeze_belief([((0, 1, 1, 1, -1), F(2, 3)), ((0, 0, 0, 0, 0), F(1, 3))])),
            (standard_model(noisy=True, shared=True), freeze_belief([((0, 1, 1, 1, -1), F(1, 2)), ((1, 1, -1, 1, 1), F(1, 2))]))]
        for model, belief in cases:
            engine = ExactRollout(model)
            for horizon in (1, 2, 3):
                own = (1, -1, 1, -1)
                self.assertEqual(engine.baseline_value_pre(belief, own, horizon),
                                 independent_world_value(model, belief, own, horizon))

    def test_myopic_choice_is_worse_for_noisy_MAP_continuation(self):
        for case in counterexamples().values():
            self.assertEqual(case["myopic_action"], 0)
            self.assertEqual(case["rollout_action"], 2)
            self.assertLess(case["R_minus_H"], 0)

    def test_full_remaining_horizon_policy_improvement(self):
        model = standard_model(noisy=True, shared=True)
        engine = ExactRollout(model)
        beliefs = [freeze_belief([((0, 0, 0, 0, 0), F(1, 2)), ((1, 0, 0, 0, 0), F(1, 2))]),
                   freeze_belief([((0, 1, 1, 1, -1), F(1, 2)), ((1, 1, -1, 1, 1), F(1, 2))])]
        states = [(0, 0, 0, 0)] + [(1, first, 1, last) for first, last in product((-1, 0, 1), repeat=2)]
        for belief, own, horizon in product(beliefs, states, (1, 2, 3)):
            self.assertLessEqual(engine.improved_value_pre(belief, own, horizon),
                                 engine.baseline_value_pre(belief, own, horizon))

    def test_interval_gate_preserves_baseline_when_bounds_overlap(self):
        estimate = (F(1, 2), F(47, 100), F(3, 5))
        error = (F(1, 100), F(5, 100), F(0))
        self.assertEqual(interval_gate(estimate, error, 0), 0)
        truth = (F(1, 2), F(49, 100), F(3, 5))
        for integer_delta in range(-5, 6):
            estimate = (truth[0], truth[1] + F(integer_delta, 100), truth[2])
            action = interval_gate(estimate, (F(0), F(5, 100), F(0)), 0)
            if action != 0:
                self.assertLess(truth[action], truth[0])
        # Invalid bounds can permit harm; no unconditional safety claim.
        invalid = interval_gate((F(1, 2), F(2, 5), F(4, 5)), (F(1, 100),) * 3, 0)
        self.assertEqual(invalid, 1)
        self.assertGreater(F(3, 5), F(1, 2))  # actual alternative Q outside its claimed interval

    def test_oracle_lifetimes_and_validity_mismatch_boundary(self):
        h, w, r = F(7, 10), F(1, 4), F(1, 20)
        distribution = {((1, -1, 1, 1), (1, 1, 1, -1)): F(1)}
        for t in range(7):
            first_error = sum(mass * (own[1] - ideal[1]) ** 2 for (own, ideal), mass in distribution.items())
            latest_error = sum(mass * (own[3] - ideal[3]) ** 2 for (own, ideal), mass in distribution.items())
            self.assertEqual(first_error, 4 * (1 - r) ** t)
            self.assertEqual(latest_error, 4 * h ** t)
            updated = {}
            for (own, ideal), mass in distribution.items():
                for event, event_probability in enumerate((h, w, r)):
                    for payload in (-1, 0, 1):
                        pair = (independent_step(own, event, payload), independent_step(ideal, event, payload))
                        updated[pair] = updated.get(pair, F(0)) + mass * event_probability / 3
            distribution = updated
        own, ideal = (0, 0, 0, 0), (1, 1, 1, 1)
        after_own, after_ideal = independent_step(own, 1, -1), independent_step(ideal, 1, -1)
        self.assertEqual(after_own[0], after_ideal[0])
        self.assertEqual((after_own[1] - after_ideal[1]) ** 2, 4)


if __name__ == "__main__":
    start, cpu = time.perf_counter(), time.process_time()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(FiniteRolloutChecks))
    report = {"schema": "hepta-finite-rollout-qualification-v3", "tests_run": result.testsRun,
              "failures": len(result.failures), "errors": len(result.errors),
              "counterexamples": counterexamples(), "policy_improvement_checked_states": 60,
              "exact_baseline_world_enumeration_cases": 9, "scientific_E_runs": 0,
              "actual_native_calls": 0, "wall_seconds": time.perf_counter() - start,
              "cpu_seconds": time.process_time() - cpu}
    Path("v3_rollout/qualification_result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if result.wasSuccessful() else 1)
