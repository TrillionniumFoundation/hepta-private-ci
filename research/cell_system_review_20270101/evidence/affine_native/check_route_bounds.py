"""Independent finite checks of sufficient consumer conditions, not an RSI test."""
import hashlib
import itertools
import json
from pathlib import Path


def selected(scores, uncertainty, threshold, minimum_margin):
    if uncertainty < 0:
        return None
    best = max(range(len(scores)), key=lambda index: (scores[index], -index))
    if uncertainty > threshold:
        return None
    if any(scores[best] - score < minimum_margin
           for index, score in enumerate(scores) if index != best):
        return None
    return best


def audit():
    trace = hashlib.sha256()
    certified_configurations = candidate_pairs = 0
    for scores in itertools.product(range(-3, 4), repeat=2):
        best = max(range(2), key=lambda index: (scores[index], -index))
        other = 1 - best
        for errors in itertools.product(range(3), repeat=2):
            radius = sum(errors)
            gap = scores[best] - scores[other]
            for margin in range(4):
                if not (gap > radius and gap >= margin + radius):
                    continue
                assert selected(scores, 0, 0, margin) == best
                certified_configurations += 1
                for candidate in itertools.product(*[range(score - error, score + error + 1)
                                                      for score, error in zip(scores, errors)]):
                    actual = selected(candidate, 0, 0, margin)
                    assert actual == best
                    trace.update(json.dumps([scores, errors, margin, candidate, actual],
                                            separators=(",", ":")).encode())
                    candidate_pairs += 1
    uncertainty_certificates = uncertainty_candidates = 0
    for old, error, threshold in itertools.product(range(7), range(4), range(7)):
        if old <= threshold:
            certified = 0 <= old - error and old + error <= threshold
            state = "nonabstain"
        else:
            certified = old - error > threshold
            state = "abstain"
        if not certified:
            continue
        uncertainty_certificates += 1
        for candidate in range(old - error, old + error + 1):
            assert candidate >= 0
            assert (candidate <= threshold) == (state == "nonabstain")
            uncertainty_candidates += 1
    # Keeping an argmax alone does not preserve the actual routing predicate.
    assert 6 > 2 + 2
    assert selected((6, 0), 0, 0, 3) == 0
    assert selected((4, 2), 0, 0, 3) is None
    # A non-strict gap can admit a tie that selects a different roster position.
    assert selected((0, 1), 0, 0, 0) == 1
    assert selected((0, 0), 0, 0, 0) == 0
    # Under a changed threshold, an unchanged uncertainty score can abstain.
    assert selected((6, 0), 2, 2, 3) == 0
    assert selected((6, 0), 2, 1, 3) is None
    return {"schema": "hepta.cell.affine-route-certificate-check.v1", "violations": 0,
            "certified_score_error_margin_configurations": certified_configurations,
            "candidate_score_pairs_checked": candidate_pairs,
            "certified_uncertainty_configurations": uncertainty_certificates,
            "candidate_uncertainties_checked": uncertainty_candidates,
            "counterexamples_checked": 3, "trace_sha256": trace.hexdigest(),
            "native_calls": 0, "production_rust_calls": 0,
            "scope": "finite checks of mathematical sufficient conditions against a separately written predicate; the README contains the general proof",
            "external_action_authority_granted": False, "holdout_task_benefit_measured": False}


if __name__ == "__main__":
    result = audit()
    Path(__file__).with_name("route_bound_result.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, sort_keys=True))
