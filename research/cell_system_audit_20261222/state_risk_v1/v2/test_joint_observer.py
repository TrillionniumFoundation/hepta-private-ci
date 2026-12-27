"""Independent finite-mixture/latent-event enumeration; not scientific E."""
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import time
import unittest

import numpy as np

from belief_kernel import moment_step, risk_scores
from test_belief_kernel import scalar_transition, independent_moments, independent_risk
from v2.joint_observer import mixture_step, new_state


def mixture_oracle(emissions, prior, payloads):
    """Expand the *joint* component/event paths using exact rational weights."""
    grid_count, horizon = len(emissions[0]) - 1, len(payloads)
    initial = [F(1, 2)] + [F(1, 2 * grid_count)] * grid_count
    paths, evidence = [], F(0)
    for component in range(grid_count + 1):
        for events in product(range(3), repeat=horizon):
            weight, target = initial[component], (False, 0, False, 0)
            for t, event in enumerate(events):
                weight *= prior[event] * emissions[t][component][event]
                target = scalar_transition(target, event, payloads[t])
            paths.append((weight, target, component, events[-1]))
            evidence += weight
    outcomes, weights, probability = [], [F(0)] * (grid_count + 1), [F(0)] * 3
    for weight, target, component, event in paths:
        posterior = weight / evidence
        outcomes.append((posterior, target))
        weights[component] += posterior
        probability[event] += posterior
    return outcomes, weights, probability


class JointObserverChecks(unittest.TestCase):
    def test_exact_joint_component_and_event_enumeration(self):
        rng = np.random.default_rng(970031)
        prior = [F(7, 10), F(1, 4), F(1, 20)]
        largest_factorization_gap = 0.
        for case in range(8):
            payloads = [int(x) for x in rng.integers(-2048, 2049, size=5)]
            if case == 0:
                payloads = [2048, 0, -2048, 2048, -2048]
            raw = rng.integers(1, 33, size=(5, 3, 3))
            emissions = []
            for table in raw:
                shared = [[F(int(value), 32) for value in row] for row in table]
                iid = [sum(row[event] for row in shared) / 3 for event in range(3)]
                emissions.append([iid] + shared)
            state, factorized = new_state(1, 3), np.zeros((1, 2, 3))
            own = (True, 1024, True, -768)
            for t in range(5):
                observed = np.array([[float(value) for value in row] for row in emissions[t]])
                state, output = mixture_step(state, np.log(observed)[None],
                                              np.array([float(p) for p in prior]), np.array([payloads[t]]))
                outcomes, weights, probability = mixture_oracle(emissions[:t + 1], prior, payloads[:t + 1])
                exact_moments = np.array([[float(v) for v in row] for row in independent_moments(outcomes)])
                np.testing.assert_allclose(output["moment"][0], exact_moments, rtol=0, atol=2e-14)
                np.testing.assert_allclose(output["weight"][0], [float(w) for w in weights], rtol=0, atol=2e-14)
                np.testing.assert_allclose(output["probability"][0], [float(p) for p in probability], rtol=0, atol=2e-14)
                values, flags = np.array([[own[1], own[3]]]), np.array([[own[0], own[2]]])
                risks = risk_scores(output["moment"], values, flags, np.array([payloads[t]]))[0]
                for action in range(3):
                    exact_risk = independent_risk(outcomes, own, payloads[t], action)
                    self.assertAlmostEqual(risks[action], float(exact_risk), places=13)
                factorized = moment_step(factorized, output["probability"], np.array([payloads[t]]))
                largest_factorization_gap = max(largest_factorization_gap,
                                               float(np.abs(factorized - output["moment"]).max()))
                own = scalar_transition(own, int(risks.argmin()), payloads[t])
        # Evidence changes posterior beliefs about *past* events through the component.
        # The marginal-q recurrence genuinely omits this; the test must detect it.
        self.assertGreater(largest_factorization_gap, .001)

    def test_future_evidence_cannot_change_saved_prefix(self):
        rng = np.random.default_rng(970032)
        emissions = np.log(rng.uniform(.01, 1., size=(8, 1, 4, 3)))
        payloads = rng.integers(-2048, 2049, size=8)
        alternative = emissions.copy()
        alternative[4:] += rng.uniform(-10, 10, size=alternative[4:].shape)
        def run(evidence):
            state, trace = new_state(1, 3), []
            for t in range(8):
                state, output = mixture_step(state, evidence[t], np.array([.7, .25, .05]), payloads[t:t + 1])
                trace.append(output)
            return trace
        original, altered = run(emissions), run(alternative)
        for left, right in zip(original[:4], altered[:4]):
            for field in left:
                np.testing.assert_array_equal(left[field], right[field])


if __name__ == "__main__":
    start, cpu = time.perf_counter(), time.process_time()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(JointObserverChecks)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = {"schema": "hepta-joint-observer-qualification-v1", "tests_run": result.testsRun,
              "failures": len(result.failures), "errors": len(result.errors),
              "independent_mixtures": 8, "horizon": 5, "components": 4,
              "qualification_seeds": [970031, 970032], "scientific_E_runs": 0,
              "actual_native_calls": 0, "wall_seconds": time.perf_counter() - start,
              "cpu_seconds": time.process_time() - cpu}
    Path("v2/joint_qualification_result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if result.wasSuccessful() else 1)
