"""Decoder arithmetic, invariance and explicit finite-precision boundaries."""
import json
from pathlib import Path
import numpy as np
from scipy.special import log_softmax

from decoder import decode, metrics


def run():
    rng = np.random.default_rng(20261225)
    logits = rng.normal(size=(127, 20))*3
    probability, logp, decision, stats = decode(logits)
    independent = log_softmax(logits, axis=1)
    error = float(np.max(abs(logp-independent)))
    assert error < 2e-14 and np.array_equal(decision, probability.argmax(1))
    shifted = decode(logits+17.)
    shift_error = float(np.max(abs(probability-shifted[0])))
    assert shift_error < 2e-15
    perturbation = rng.normal(size=logits.shape)*1e-5
    actual = float(np.max(abs(decode(logits+perturbation)[0]-probability)))
    bound = float(np.max(abs(perturbation))/2)
    assert actual <= bound
    tail = decode(np.array([[1000., -1000.]]))
    tail_metric = metrics(*tail[:3], np.array([1]))
    assert tail_metric["mean_nll"] == 2000. and tail[0][0, 1] == 0
    # Real monotonicity does not imply strictly monotone rounded exp words.
    tied = decode(np.array([[0., 1e-18]]))
    assert tied[2].tolist() == [1] and tied[3]["probability_argmax_mismatch"] == 1
    return dict(status="passed", independent_logsoftmax_max_error=error,
        common_shift_error=shift_error, observed_probability_perturbation=actual,
        half_logit_perturbation_bound=bound, underflow_case=tail_metric,
        rounded_argmax_counterexample=tied[3], numerical_profile=stats,
        global_claim="Exact real C-infinity/simplex theorem; finite FP64 profile qualified separately")


if __name__ == "__main__":
    result = run(); (Path(__file__).parent/"CHECKS.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result))
