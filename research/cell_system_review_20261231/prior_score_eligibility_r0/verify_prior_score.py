"""Deterministic algebraic score verification; no sampled learning trial."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import hashlib
import importlib.util
import json
import sys
import time

from analytic_prior_score import (Q24, negative_log_score, parameter_marginal,
                                 predictive_score_branches, q24_rne,
                                 tangent_forward_evidence)

DEPENDENCY = Path(__file__).resolve().parent.parent / "prior_edit_state_reference_r0" / "prior_edit_exact.py"
DEPENDENCY_SHA = "9b98d3b01f2267bd1e3d082f093e7c8dba31d3aa662ffdf861828c16aec02a9a"
if hashlib.sha256(DEPENDENCY.read_bytes()).hexdigest() != DEPENDENCY_SHA:
    raise RuntimeError("frozen prior-reference dependency changed")
spec = importlib.util.spec_from_file_location("frozen_prior_edit_reference", DEPENDENCY)
prior = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = prior
spec.loader.exec_module(prior)


def encode(value):
    if type(value) is F:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    raise TypeError(type(value).__name__)


def rejected(call):
    try:
        call()
    except ValueError as error:
        return str(error)
    raise AssertionError("expected rejection")


def run():
    started = time.monotonic()
    atoms = ((F(5, 8), F(1, 16)), (F(5, 8), F(3, 8)),
             (F(7, 8), F(1, 16)), (F(7, 8), F(3, 8)))
    model = prior.Model(atoms, (F(1, 4),) * 4)
    rows, conditional_means = [], []
    derivative_comparisons = 0
    largest_quantization_error = F()
    largest_rounded_sum = 0
    first_nonzero_rounded_sum = None
    for length in range(6):
        for history in product((-1, 1), repeat=length):
            before = prior.replay(model, history)
            before_saved = prior.saved(before)
            branches = predictive_score_branches(before)
            mean = [F()] * 4
            assert sum(branch[0] for branch in branches.values()) == 1
            for observation in (-1, 1):
                after = prior.advance(before, observation)
                score = negative_log_score(before, after)
                probability = after.evidence / before.evidence
                assert branches[observation] == (probability, score)
                assert sum(score) == 0
                assert max(abs(g) for g in score) <= 1
                assert sum(abs(g) for g in score) <= 2
                independent = []
                for i in range(4):
                    old_z, old_dz = tangent_forward_evidence(atoms, model.weights, history, i)
                    new_z, new_dz = tangent_forward_evidence(atoms, model.weights,
                                                          history + (observation,), i)
                    assert old_z == before.evidence and new_z == after.evidence
                    derivative = old_dz / old_z - new_dz / new_z
                    assert derivative == score[i]
                    independent.append(derivative)
                    derivative_comparisons += 1
                    mean[i] += probability * score[i]
                quantized = tuple(q24_rne(g) for g in score)
                errors = tuple(abs(F(q, Q24) - g) for q, g in zip(quantized, score))
                assert max(errors) <= F(1, 2 * Q24)
                assert abs(sum(quantized)) <= 2
                assert sum(abs(q) for q in quantized) <= 2 * Q24 + 2
                largest_quantization_error = max(largest_quantization_error, *errors)
                largest_rounded_sum = max(largest_rounded_sum, abs(sum(quantized)))
                row = {"history": history, "observation": observation,
                       "probability": probability, "parameter_before": parameter_marginal(before),
                       "parameter_after": parameter_marginal(after), "score": score,
                       "independent_tangent_score": independent,
                       "q24": quantized, "rounded_sum": sum(quantized),
                       "coordinate_quantization_error": errors}
                rows.append(row)
                if sum(quantized) != 0 and first_nonzero_rounded_sum is None:
                    first_nonzero_rounded_sum = row
            assert mean == [F()] * 4
            assert prior.saved(before) == before_saved
            conditional_means.append({"history": history, "weighted_score_mean": mean})

    # Installing the posterior as a new prior while retaining the same history
    # applies the parameter likelihood twice. This is not a second observation.
    history = (1, 1, 1)
    before = prior.replay(model, history)
    original = prior.saved(before)
    posterior_weights = parameter_marginal(before)
    fitted = prior.Model(atoms, posterior_weights)
    repeated = prior.replace_prior(before, fitted)
    likelihoods = tuple(mass * before.evidence / weight
                        for mass, weight in zip(posterior_weights, model.weights))
    squared_raw = tuple(weight * likelihood * likelihood
                        for weight, likelihood in zip(model.weights, likelihoods))
    squared_normalizer = sum(squared_raw)
    expected_twice = tuple(mass / squared_normalizer for mass in squared_raw)
    assert parameter_marginal(repeated) == expected_twice
    assert expected_twice != posterior_weights
    assert repeated.cursor == before.cursor and prior.saved(before) == original
    likelihood_variance = sum(weight * (likelihood - before.evidence) ** 2
                              for weight, likelihood in zip(model.weights, likelihoods))
    assert repeated.evidence - before.evidence == likelihood_variance / before.evidence
    assert repeated.evidence > before.evidence

    different = prior.Model(atoms[:-1] + ((F(3, 4), atoms[-1][1]),), model.weights)
    sparse_prior = prior.Model(atoms, (F(1, 2), F(1, 2), F(), F()))
    sparse_before = prior.replay(sparse_prior, (1,))
    rejection_results = {
        "model_drift": rejected(lambda: negative_log_score(before, prior.replay(different, (1,) * 4))),
        "same_cursor": rejected(lambda: negative_log_score(before, before)),
        "zero_prior_logit": rejected(lambda: negative_log_score(sparse_before, prior.advance(sparse_before, 1))),
    }
    ties = (F(1, 2 * Q24), F(3, 2 * Q24), F(-1, 2 * Q24), F(-3, 2 * Q24))
    assert tuple(q24_rne(value) for value in ties) == (0, 2, 0, -2)
    checks = ["posterior_score_equals_independent_forward_tangent",
              "both_causal_pre_feedback_branches_equal_actual_scores",
              "exact_zero_sum_and_linf_l1_bounds", "model_conditional_score_mean_zero",
              "q24_coordinate_l1_sum_error_bounds_and_ties_even",
              "same_history_posterior_as_prior_squares_parameter_likelihood",
              "in_sample_evidence_gain_equals_likelihood_variance_over_evidence",
              "changed_model_rejected", "same_cursor_rejected", "zero_prior_logits_rejected"]
    result = {
        "schema": "hepta.prior-score-eligibility.exact-reference.r0",
        "status": "passed", "checks": checks, "summary_check_count": len(checks),
        "scope": "Finite prior-logit NLL identity and quantization reference; not native execution or a learned system.",
        "model": {"atoms": atoms, "weights": model.weights},
        "unique_histories": len(conditional_means), "observed_next_label_cases": len(rows),
        "independent_derivative_comparisons": derivative_comparisons,
        "causal_branch_comparisons": len(rows), "conditional_mean_checks": conditional_means,
        "cases": rows, "largest_quantization_error": largest_quantization_error,
        "largest_absolute_rounded_sum": largest_rounded_sum,
        "first_nonzero_rounded_sum": first_nonzero_rounded_sum,
        "double_counting": {"history": history, "before": original,
                            "parameter_likelihoods": likelihoods, "new_prior": posterior_weights,
                            "retained_history_reweighted_state": prior.saved(repeated),
                            "normalized_squared_likelihood_parameter_marginal": expected_twice,
                            "likelihood_variance": likelihood_variance,
                            "in_sample_evidence_increase": repeated.evidence - before.evidence,
                            "original_unchanged": prior.saved(before) == original},
        "rejections": rejection_results,
        "source_sha256": {name: hashlib.sha256(Path(name).read_bytes()).hexdigest()
                          for name in ("analytic_prior_score.py", "verify_prior_score.py")},
        "dependency_sha256": DEPENDENCY_SHA,
        "random_draws": 0, "scientific_samples": 0, "HIA_native_calls": 0,
        "owner_adoptions": 0, "trained_weight_updates": 0,
        "wall_seconds_before_result": time.monotonic() - started,
    }
    Path("RESULT_R0.json").write_text(json.dumps(result, default=encode, ensure_ascii=False,
                                               sort_keys=True, indent=2) + "\n")
    print(json.dumps({key: result[key] for key in ("status", "summary_check_count", "unique_histories",
                     "observed_next_label_cases", "independent_derivative_comparisons",
                     "largest_absolute_rounded_sum")}))


if __name__ == "__main__":
    run()
