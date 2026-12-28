"""Synthetic gradient/frozen-label checks only. Never calls fit_once/minimize."""
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.special import logsumexp
from fit import panel, metrics, values_gradient, top1, original_energy_gradient


def run():
    h = np.array([[1., .2], [-.3, 1.], [.4, -.5]])
    full = np.array([[.2, -.1, .3, .1, -.5, .4], [.1, .2, -.1, .3, .5, -.2], [-.2, .4, .1, -.3, .2, .0]])
    writable, labels = np.array([1, 3]), np.array([5, 1, 4])
    frozen_ids = np.array([0, 2, 4, 5])
    def make(labels):
        parent = {"s_hidden":h, "s_selected_logits":full[:, writable],
            "s_frozen_logmass":logsumexp(full[:, frozen_ids], axis=1),
            "s_log_partition":logsumexp(full, axis=1), "s_labels":labels,
            "s_label_logits":full[np.arange(3), labels],
            "s_frozen_max_logit":full[:, frozen_ids].max(axis=1),
            "s_frozen_top1_token":frozen_ids[full[:, frozen_ids].argmax(axis=1)]}
        return panel(parent, "s", writable)
    update = np.array([[.15, -.25], [.2, .1]])
    s = make(labels)
    measured, _ = metrics(s, update, writable)
    changed = full.copy()
    changed[:, writable] += h@update
    old_log = full-logsumexp(full, axis=1)[:, None]
    new_log = changed-logsumexp(changed, axis=1)[:, None]
    direct_delta = old_log[np.arange(3), labels]-new_log[np.arange(3), labels]
    direct_kl = np.sum(np.exp(old_log)*(old_log-new_log), axis=1)
    assert np.max(np.abs(direct_delta-measured["delta_nll"])) < 2e-14
    assert np.max(np.abs(direct_kl-measured["forward_kl"])) < 2e-14
    assert measured["frozen_true_label_rows"] == 2
    partition_difference = float(np.max(np.abs(s["old_partition_grouped"]-s["log_partition"])))
    assert measured["parent_partition_grouped_vs_archived_max_abs_difference"] == partition_difference
    gradient_checks = []
    for kind, stats in (("mean_delta", s), ("path", make(np.array([1, 3, 1])))):
        value, gradient = values_gradient(stats, update, kind)
        numerical = np.empty_like(update)
        step = 1e-6
        for index in np.ndindex(update.shape):
            direction = np.zeros_like(update)
            direction[index] = step
            numerical[index] = (values_gradient(stats, update+direction, kind)[0]
                                -values_gradient(stats, update-direction, kind)[0])/(2*step)
        error = float(np.max(np.abs(numerical-gradient)))
        assert error < 2e-8
        gradient_checks.append(dict(kind=kind, maximum_absolute_gradient_error=error, value=value))
    tied = top1(np.array([[2., 2.], [2., 2.]]), np.array([3, 1]), np.array([2., 1.]), np.array([0, 0]))
    assert tied.tolist() == [0, 1]
    # A deliberately nonorthogonal basis distinguishes the original objective from ||Z||^2/2.
    nonorthogonal = np.array([[1., .1], [.05, .9], [.2, -.1]])
    flat = update.ravel()
    energy, gradient = original_energy_gradient(nonorthogonal, flat, update.shape)
    metric = np.kron(nonorthogonal.T@nonorthogonal, np.eye(2))
    energy_error = abs(energy-.5*float(flat@metric@flat))
    numerical = np.empty_like(flat)
    for index in range(len(flat)):
        direction = np.zeros_like(flat)
        direction[index] = 1e-6
        numerical[index] = (original_energy_gradient(nonorthogonal, flat+direction, update.shape)[0]
                            -original_energy_gradient(nonorthogonal, flat-direction, update.shape)[0])/2e-6
    energy_gradient_error = float(np.max(np.abs(numerical-gradient)))
    assert energy_error < 1e-14 and energy_gradient_error < 2e-8
    return dict(passed=True, synthetic_checks=4, full_vocabulary_delta_max_error=float(np.max(np.abs(direct_delta-measured["delta_nll"]))),
        full_vocabulary_kl_max_error=float(np.max(np.abs(direct_kl-measured["forward_kl"]))),
        gradients=gradient_checks, original_token_id_ties_passed=True,
        parent_partition_difference_reported=partition_difference,
        original_energy_value_error=energy_error,
        original_energy_gradient_max_error=energy_gradient_error,
        optimizer_calls=0, actual_panel_reads=0, model_calls=0)


if __name__ == "__main__":
    base = Path(__file__).resolve().parent
    result = run()
    result["source_sha256"] = {name:hashlib.sha256((base/name).read_bytes()).hexdigest()
        for name in ("fit.py", "run.py", "check.py", "PROTOCOL.json")}
    with (base/"PREPARATION_CHECKS.json").open("x") as stream:
        json.dump(result, stream, indent=2); stream.write("\n")
    print(json.dumps(result, indent=2))
