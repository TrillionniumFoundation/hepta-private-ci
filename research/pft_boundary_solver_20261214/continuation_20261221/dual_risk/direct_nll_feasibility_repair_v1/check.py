"""Two small synthetic checks; no archived-candidate repair or model execution."""
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.special import logsumexp
from repair import minimum_correction, load_helper


def run():
    null = np.array([[1., .1], [.2, 1.], [-.1, .3]])
    gradients = (np.array([[1., -.2], [.3, .7], [.2, -.4]]),
                 np.array([[-.2, .8], [.9, -.1], [.4, .2]]))
    rhs = np.array([-1e-3, -2e-3])
    correction, dz, report = minimum_correction(null, gradients, rhs)
    metric = np.kron(null.T@null, np.eye(2))
    jacobian = np.stack([(null.T@g).ravel() for g in gradients])
    kkt = np.block([[metric, jacobian.T], [jacobian, np.zeros((2, 2))]])
    independent = np.linalg.solve(kkt, np.r_[np.zeros(4), rhs])[:4].reshape(2, 2)
    difference = float(np.max(np.abs(dz-independent)))
    assert difference < 1e-14
    assert np.max(np.abs(jacobian@dz.ravel()-rhs)) < 1e-14
    assert abs(report["correction_energy"]-.5*float(np.sum(correction**2))) < 1e-18
    original = np.array([[.7, -.4], [.2, 1.1], [-.6, .9]])
    saved_difference = (original+correction)-original
    saved_linear_residual = np.array([np.sum(g*saved_difference) for g in gradients])-rhs
    linear_limit = 1e-8*max(float(np.max(np.abs(rhs))), 1e-12)
    assert np.max(np.abs(saved_linear_residual)) <= linear_limit
    try:
        minimum_correction(null, (gradients[0], gradients[0]), rhs)
    except ValueError:
        rank_failure_preserved = True
    else:
        raise AssertionError("rank-deficient gradients were accepted")
    helper = load_helper(Path(__file__).resolve().parent.parent/"direct_nll_diagnostic_v1/fit.py")
    h = np.array([[1., .2], [-.3, 1.], [.4, -.5]])
    logits = np.array([[.2, -.1, .3, .1, -.5, .4], [.1, .2, -.1, .3, .5, -.2], [-.2, .4, .1, -.3, .2, .0]])
    writable, frozen = np.array([1, 3]), np.array([0, 2, 4, 5])
    u = np.array([[.15, -.25], [.2, .1]])
    du = np.array([[.03, -.01], [-.02, .04]])
    actual_du = (u+du)-u
    checked = []
    for reduction, labels in (("path", np.array([1, 3, 1])), ("mean_delta", np.array([5, 1, 4]))):
        parent = {"s_hidden":h, "s_selected_logits":logits[:, writable],
            "s_frozen_logmass":logsumexp(logits[:, frozen], axis=1),
            "s_log_partition":logsumexp(logits, axis=1), "s_labels":labels,
            "s_label_logits":logits[np.arange(3), labels],
            "s_frozen_max_logit":logits[:, frozen].max(axis=1),
            "s_frozen_top1_token":frozen[logits[:, frozen].argmax(axis=1)]}
        stats = helper.panel(parent, "s", writable)
        before, gradient = helper.values_gradient(stats, u, reduction)
        after, _ = helper.values_gradient(stats, u+du, reduction)
        quadratic = .25*float(np.sum((h@actual_du)**2))/(1 if reduction == "path" else len(h))
        upper = before+float(np.sum(gradient*actual_du))+quadratic
        assert after <= upper
        checked.append(dict(kind=reduction, actual=after, upper=upper, upper_slack=upper-after))
    return dict(passed=True, synthetic_groups=2, nonorthogonal_original_metric_kkt_max_error=difference,
        saved_candidate_linear_residual_max=float(np.max(np.abs(saved_linear_residual))),
        saved_candidate_linear_residual_limit=linear_limit,
        rank_failure_preserved=rank_failure_preserved, taylor_checks=checked,
        archived_candidate_repairs=0, optimizer_calls=0, actual_panel_reads=0, model_calls=0)


if __name__ == "__main__":
    base = Path(__file__).resolve().parent
    result = run()
    result["source_sha256"] = {name:hashlib.sha256((base/name).read_bytes()).hexdigest()
        for name in ("repair.py", "check.py", "PROTOCOL.json")}
    with (base/"PREPARATION_CHECKS.json").open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result, indent=2))
