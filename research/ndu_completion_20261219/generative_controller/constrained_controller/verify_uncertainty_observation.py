"""Independent Decimal and boundary checks for normalized-score observations."""
import copy
from decimal import Decimal, localcontext
import hashlib
import json
import math
from pathlib import Path
import random
import struct

from uncertainty_observation import initial_confidence_features, step_statistics


def binary32(value):
    return struct.unpack("!f", struct.pack("!f", value))[0]


def reference(scores, selected):
    with localcontext() as context:
        context.prec = 100
        xs = [Decimal.from_float(value) for value in scores]
        maximum = max(xs)
        exponentials = [(value - maximum).exp() for value in xs]
        total = sum(exponentials)
        probabilities = [value / total for value in exponentials]
        log_probabilities = [(value - maximum) - total.ln() for value in xs]
        entropy = -sum(p * logp for p, logp in zip(probabilities, log_probabilities))
        return float(-log_probabilities[selected]), float(entropy)


def observation(index, selected, ids, scores):
    return {"step_index": index, "selected_token_id": selected, "support_token_ids": ids,
            "post_warper_scores": scores, **step_statistics(ids, scores, selected)}


def main():
    checks = []
    rng = random.Random(20261219)
    cases = [[0.0], [0.0, 0.0], [0.0] * 21, [1000.0, -1000.0]]
    cases += [[binary32(rng.uniform(-40, 40)) for _ in range(2 + index % 25)] for index in range(40)]
    maximum_error = 0.0
    for index, scores in enumerate(cases):
        selected = index % len(scores)
        actual = step_statistics(list(range(len(scores))), scores, selected)
        nll, entropy = reference(scores, selected)
        errors = [abs(actual["selected_normalized_score_nll"] - nll), abs(actual["normalized_score_entropy_nats"] - entropy)]
        maximum_error = max(maximum_error, *errors)
        assert errors[0] <= 1e-12 * max(1, abs(nll)) and errors[1] <= 1e-12
        assert 0 <= actual["normalized_score_entropy"] <= 1
        checks.append("100-digit independent normalized-score evaluation " + str(index))
    assert step_statistics([1], [7.0], 1)["normalized_score_entropy"] == 0
    assert abs(step_statistics(list(range(21)), [0.0] * 21, 0)["normalized_score_entropy"] - 1) <= 1e-15
    checks.append("singleton entropy zero and more than twenty tied finite scores retained")
    assert step_statistics([1, 2, 3], [-1.0, 0.0, 1.0], 3) == step_statistics([1, 2, 3], [1048575.0, 1048576.0, 1048577.0], 3)
    checks.append("exact binary32 common score shift invariance")
    steps = [observation(0, 10, [10, 11], [0.0, 0.0]), observation(1, 12, [12], [0.0]),
             observation(2, 151643, [151643, 151645], [10.0, -10.0])]
    result = initial_confidence_features(steps, [10, 12, 151643], [151643, 151645])
    expected = [math.log(2) / 32, math.log(2) / 16, 0.5]
    assert all(abs(a - b) <= 1e-15 for a, b in zip(result, expected))
    changed = copy.deepcopy(steps)
    changed[-1] = observation(2, 151643, [151643, 151645], [-1000.0, 1000.0])
    assert initial_confidence_features(changed, [10, 12, 151643], [151643, 151645]) == result
    checks.append("mean/max scaling and terminal EOS exclusion")
    clipped = [observation(0, 10, [10, 11], [-1000.0, 1000.0]), steps[-1]]
    clipped[-1] = {**clipped[-1], "step_index": 1}
    assert initial_confidence_features(clipped, [10, 151643], [151643, 151645])[:2] == [1.0, 1.0]
    checks.append("mean and maximum normalized-score NLL clip at one")
    for name, args in [
        ("empty", ([], [], 0)), ("duplicate", ([1, 1], [0.0, 0.0], 1)),
        ("unordered", ([2, 1], [0.0, 0.0], 1)), ("selected absent", ([1], [0.0], 2)),
        ("nonfinite", ([1], [float("inf")], 1)), ("not retained binary32", ([1], [0.1], 1))]:
        try:
            step_statistics(*args)
        except ValueError:
            checks.append("reject " + name)
        else:
            raise AssertionError("accepted " + name)
    changed = copy.deepcopy(steps)
    changed[0]["selected_normalized_score_nll"] += 0.01
    for name, candidate, token_ids in [("changed statistic", changed, [10, 12, 151643]),
                                       ("premature EOS", steps, [151643, 12, 151643]),
                                       ("missing EOS", steps, [10, 12, 13])]:
        try:
            initial_confidence_features(candidate, token_ids, [151643, 151645])
        except ValueError:
            checks.append("reject " + name)
        else:
            raise AssertionError("accepted " + name)
    here = Path(__file__).resolve().parent
    report = {"schema": "hepta.ndu.normalized-score-observation-verification.v1", "passed": True,
              "check_count": len(checks), "checks": checks, "maximum_absolute_error_vs_decimal": maximum_error,
              "independent_decimal_precision": 100, "actual_model_calls": 0, "real_scoring_targets_read": False,
              "gpu_sampling_probability_bitwise_identity_claim": False,
              "source_sha256": {name: hashlib.sha256((here / name).read_bytes()).hexdigest() for name in
                                ("uncertainty_observation.py", "verify_uncertainty_observation.py")}}
    (here / "UNCERTAINTY_VERIFICATION.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "checks"}))


if __name__ == "__main__":
    main()
