"""Pure numerical review against SciPy; no task targets or held-out scores."""
import hashlib
import json
from pathlib import Path

import numpy as np

from .independent_oracle import Oracle
from .model import Model


def review():
    accuracies = {"coarse": .62, "medium": .78, "precise": .93}
    arguments = [0., 1e-14, 1e-9, .125, .499999, .5, .5000001,
                 1., 10., 39.99999, 40., 100.]
    errors = dict(transition=0., semigroup=0., mass=0., posterior=0.,
                  evidence=0., forecast=0., simultaneous=0.)
    minimum_weight = 1.0
    matrix_cases = 0
    observation_cases = 0
    for rate in [.0625, .7, 1., 3.5, 100.]:
        model = Model.authored(rate, accuracies)
        oracle = Oracle(float(model.rate[0]), model.accuracy_by_sensor)
        for arg in arguments:
            elapsed = arg / float(model.rate[0])
            candidate = model.transition_matrix(elapsed)
            reference = oracle.transition(elapsed).T
            errors['transition'] = max(errors['transition'],
                                        float(np.max(np.abs(candidate-reference))))
            split = model.transition_matrix(elapsed / 2)
            errors['semigroup'] = max(errors['semigroup'],
                                      float(np.max(np.abs(split @ split-candidate))))
            errors['mass'] = max(errors['mass'], float(np.max(np.abs(candidate.sum(axis=1)-1))))
            minimum_weight = min(minimum_weight, float(candidate.min()))
            matrix_cases += 1
        state, reference_state = model.initial(), oracle.initial()
        for i in range(240):
            observation = -1 if i % 3 == 0 else 1
            sensor = model.sensors[i % 3]
            elapsed = arguments[i % len(arguments)] / float(model.rate[0])
            state, evidence = model.observe(state, observation, sensor, elapsed)
            reference_state, ref_evidence = oracle.observe(reference_state, observation, sensor, elapsed)
            errors['posterior'] = max(errors['posterior'], float(np.max(np.abs(
                state.probabilities-np.asarray(reference_state.probabilities)))))
            errors['evidence'] = max(errors['evidence'], abs(evidence-ref_evidence))
            checkpoint = model.checkpoint(state)
            prediction = model.forecast(state, .03, .7)
            errors['forecast'] = max(errors['forecast'], abs(
                prediction.probability_plus-oracle.forecast(reference_state, .03, .7)))
            assert model.checkpoint(state) == checkpoint, "forecast mutated its input state"
            assert np.array_equal(model.restore(checkpoint).probabilities, state.probabilities)
            observation_cases += 1
        joint, joint_evidence = model.observe_many(state, {"coarse": 1, "precise": -1}, .137)
        a, ea = oracle.observe(reference_state, 1, "coarse", .137)
        b, eb = oracle.observe(a, -1, "precise", 0.)
        errors['simultaneous'] = max(errors['simultaneous'],
            float(np.max(np.abs(joint.probabilities-np.asarray(b.probabilities)))),
            abs(joint_evidence-ea*eb))
        assert model.dumps() == Model.loads(model.dumps()).dumps()
    tolerance = 2e-11
    assert minimum_weight >= -1e-15
    assert max(errors.values()) < tolerance
    path = Path(__file__).parent
    return {
        "scope": "numerics_only; no_task_benchmark_or_holdout_labels_read",
        "model_source_sha256": hashlib.sha256((path / "model.py").read_bytes()).hexdigest(),
        "oracle_source_sha256": hashlib.sha256((path / "independent_oracle.py").read_bytes()).hexdigest(),
        "matrix_cases": matrix_cases, "observation_cases": observation_cases,
        "rates": [.0625, .7, 1., 3.5, 100.], "dimensionless_arguments": arguments,
        "max_absolute_errors": errors, "minimum_transition_weight": minimum_weight,
        "input_state_immutability_passed": True, "same_runtime_roundtrip_passed": True,
        "predeclared_tolerance": tolerance, "passed": True,
        "limitations": ["Finite numerical checks, not outward-rounded all-input proof.",
                        "Serialization checked only inside this runtime.",
                        "No statistical task quality or generalization claim."]}


if __name__ == "__main__":
    result = review()
    (Path(__file__).parent / "INDEPENDENT_NUMERICAL_REVIEW.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
