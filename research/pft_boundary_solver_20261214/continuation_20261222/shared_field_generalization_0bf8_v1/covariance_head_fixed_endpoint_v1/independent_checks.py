"""Independent full-coordinate fixed-endpoint KKT and log-probability checks."""
import time
import numpy as np
from scipy.special import logsumexp

def kkt_reference_checks(train_hidden, target_hidden, protection_hidden, endpoint,
                         right_q, right_e, core_covariance):
    wall, cpu = time.perf_counter(), time.process_time()
    x = np.asarray(train_hidden, dtype=np.float64)
    h = np.asarray(target_hidden, dtype=np.float64).T
    p = np.asarray(protection_hidden, dtype=np.float64).T
    d = np.asarray(endpoint, dtype=np.float64)
    if x.shape != (64, 128) or h.shape != (128, 8) or p.shape != (128, 32):
        raise ValueError("independent fixed shape guard")
    c = np.zeros((128, 128), dtype=np.float64)
    for row in x:
        c += np.outer(row, row) / 64.0
    eps = float(sum(c[i, i] for i in range(128)) / 128.0)
    if eps <= 0 or not np.isfinite(eps):
        raise ValueError("independent nonpositive trace guard")
    q = c + eps * np.eye(128)
    constraints = np.column_stack((h, p))
    rhs = np.zeros((168, 8), dtype=np.float64)
    rhs[128:136] = np.eye(8)
    output = {}
    references = {}
    for family, metric, observed_right in [("weighted", q, right_q),
                                           ("euclidean", np.eye(128), right_e)]:
        system = np.block([[metric, constraints],
                           [constraints.T, np.zeros((40, 40))]])
        solved = np.linalg.solve(system, rhs)
        reference = solved[:128].T
        references[family] = reference
        max_patch_error = 0.0
        coordinates = 0
        for start in range(0, len(d), 2048):
            stop = min(start + 2048, len(d))
            expected_patch = d[start:stop] @ reference
            observed_patch = d[start:stop] @ observed_right
            max_patch_error = max(max_patch_error,
                                  float(np.max(np.abs(expected_patch - observed_patch))))
            coordinates += int(expected_patch.size)
        output[family] = {
            "right_factor_max_abs_difference": float(np.max(np.abs(reference - observed_right))),
            "all_patch_coordinates_max_abs_difference": max_patch_error,
            "all_patch_coordinates_checked": coordinates,
            "stationarity_and_constraints_max_residual": float(np.max(np.abs(system @ solved - rhs))),
            "right_target_max_residual": float(np.max(np.abs(reference @ h - np.eye(8)))),
            "right_protection_max_residual": float(np.max(np.abs(reference @ p))),
            "system_condition": float(np.linalg.cond(system))}
    output["covariance_outer_product_max_abs_difference"] = float(np.max(np.abs(c - core_covariance)))
    output["epsilon"] = eps
    output["method"] = "full-original-coordinate equality KKT; separate per-row outer-product covariance"
    output["requires_protection_and_projected_target_full_column_rank"] = True
    output["gradient_calls"] = 0
    output["optimizer_calls"] = 0
    output["wall_seconds"] = time.perf_counter() - wall
    output["cpu_seconds"] = time.process_time() - cpu
    output["floating_point_diagnostics_are_interval_bounds"] = False
    return output

def independent_metrics(parent_logits, edited_logits, labels, tasks):
    parent = np.asarray(parent_logits, dtype=np.float64)
    edited = np.asarray(edited_logits, dtype=np.float64)
    labels = np.asarray(labels, dtype=np.int64)
    tasks = np.asarray(tasks, dtype=np.int64)
    if parent.shape != edited.shape or parent.ndim != 2 or parent.shape[1] != 50304:
        raise ValueError("independent full vocabulary shape guard")
    if not np.isfinite(parent).all() or not np.isfinite(edited).all():
        raise ValueError("independent nonfinite scores")
    lp = parent - logsumexp(parent, axis=1, keepdims=True)
    le = edited - logsumexp(edited, axis=1, keepdims=True)
    rows = np.arange(len(labels))
    changes = lp[rows, labels] - le[rows, labels]
    kl = np.sum(np.exp(lp) * (lp - le), axis=1)
    values = []
    for task in sorted(set(map(int, tasks))):
        index = np.flatnonzero(tasks == task)
        values.append({"task": task,
                       "parent_nll": float(np.sum(-lp[index, labels[index]]) / len(index)),
                       "edited_nll": float(np.sum(-le[index, labels[index]]) / len(index)),
                       "delta_nll": float(np.sum(changes[index]) / len(index)),
                       "kl": float(np.sum(kl[index]) / len(index))})
    if not values or len(values) % 4:
        raise ValueError("independent task count must permit exact worst quarter")
    sorted_changes = sorted((v["delta_nll"] for v in values), reverse=True)
    quarter = len(values) // 4
    return {"task_rows": values,
            "mean_delta_nll": float(sum(sorted_changes) / len(values)),
            "worst_quarter_delta_nll": float(sum(sorted_changes[:quarter]) / quarter),
            "mean_kl": float(sum(v["kl"] for v in values) / len(values)),
            "argmax_changes": int(np.count_nonzero(parent.argmax(1) != edited.argmax(1))),
            "max_logit_change": float(np.max(np.abs(parent - edited))),
            "full_vocabulary_coordinates_per_head": int(parent.size)}
