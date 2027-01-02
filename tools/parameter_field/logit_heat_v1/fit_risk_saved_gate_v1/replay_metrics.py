"""Full-vocabulary metrics on cached hidden rows and actual saved-byte replay."""
import hashlib
import math
import time
import numpy as np


def log_probabilities(logits):
    logits = np.asarray(logits, dtype=np.float64)
    shifted = logits-np.max(logits, axis=1, keepdims=True)
    return shifted-np.log(np.sum(np.exp(shifted), axis=1, keepdims=True))


def scalar_logsumexp(row):
    maximum = max(float(x) for x in row)
    return maximum+math.log(math.fsum(math.exp(float(x)-maximum) for x in row))


def replay(hidden, labels, articles, head, residual, dtype, deadline):
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    dt = np.dtype(dtype).type
    if dt not in (np.float32, np.float64):
        raise ValueError("explicit F32/F64 endpoint arithmetic")
    hidden = np.asarray(hidden)
    n, v = len(hidden), len(head)
    if hidden.ndim != 2 or hidden.shape[1] != head.shape[1] or not np.isfinite(hidden).all():
        raise ValueError("finite replay hidden rows")
    if labels is not None:
        labels = np.asarray(labels)
        if labels.shape != (n,) or labels.dtype.kind not in "iu" or np.any(labels < 0) or np.any(labels >= v):
            raise ValueError("replay labels")
    if articles is not None:
        articles = np.asarray(articles)
        if labels is None or articles.shape != (n,) or articles.dtype.kind not in "iu":
            raise ValueError("article row identity")
        unique, counts = np.unique(articles, return_counts=True)
        if np.any(counts != 2) or len(unique) % 4:
            raise ValueError("two-position articles and exact quarter tail")
    costs = {k: 0.0 for k in ("head_conversion_wall_seconds", "head_matmul_wall_seconds",
                              "kernel_wall_seconds", "residual_matmul_wall_seconds",
                              "addition_wall_seconds", "metrics_wall_seconds")}
    clock = time.perf_counter()
    matrix = np.asarray(head, dtype=dt)
    costs["head_conversion_wall_seconds"] += time.perf_counter()-clock
    names = ["parent_argmax", "candidate_argmax", "kl_parent_candidate", "max_abs_logit_change",
             "logit_change_range", "parent_expected_logit_change"]
    if labels is not None:
        names += ["parent_nll", "candidate_nll", "parent_target_margin", "candidate_target_margin",
                  "label_logit_change", "nll_directional_derivative_at_zero"]
    chunks = {k: [] for k in names}
    hashes = {k: hashlib.sha256() for k in ("parent_logits", "candidate_logits", "raw_sparse_residual")}
    independent_errors = []
    for offset in range(0, n, 16):
        if time.perf_counter() > deadline:
            raise TimeoutError("declared science replay deadline")
        stop = min(offset+16, n)
        x = np.asarray(hidden[offset:stop], dtype=dt)
        clock = time.perf_counter()
        parent = x@matrix.T
        costs["head_matmul_wall_seconds"] += time.perf_counter()-clock
        delta, compute = residual.evaluate(x, dt)
        for key in ("kernel_wall_seconds", "residual_matmul_wall_seconds"):
            costs[key] += compute[key]
        clock = time.perf_counter()
        candidate = parent.copy()
        candidate[:, residual.columns] += delta
        costs["addition_wall_seconds"] += time.perf_counter()-clock
        if (parent.dtype != np.dtype(dt) or candidate.dtype != np.dtype(dt) or
                not np.isfinite(parent).all() or not np.isfinite(candidate).all()):
            raise ValueError("finite declared-dtype full vocabulary endpoint logits")
        for key, value in (("parent_logits", parent), ("candidate_logits", candidate), ("raw_sparse_residual", delta)):
            hashes[key].update(np.ascontiguousarray(value).tobytes())
        clock = time.perf_counter()
        before, after = log_probabilities(parent), log_probabilities(candidate)
        probability = np.exp(before)
        effective_delta = candidate.astype(np.float64)-parent.astype(np.float64)
        expected_delta = np.sum(probability*effective_delta, axis=1)
        values = {"parent_argmax": np.argmax(parent, axis=1), "candidate_argmax": np.argmax(candidate, axis=1),
                  "kl_parent_candidate": np.sum(probability*(before-after), axis=1),
                  "max_abs_logit_change": np.max(np.abs(effective_delta), axis=1),
                  "logit_change_range": np.max(effective_delta, axis=1)-np.min(effective_delta, axis=1),
                  "parent_expected_logit_change": expected_delta}
        if labels is not None:
            y = labels[offset:stop]
            rows = np.arange(stop-offset)
            parent_rivals, candidate_rivals = parent.astype(np.float64), candidate.astype(np.float64)
            parent_rivals[rows, y] = candidate_rivals[rows, y] = -np.inf
            label_delta = effective_delta[rows, y]
            values.update(parent_nll=-before[rows, y], candidate_nll=-after[rows, y],
                          parent_target_margin=parent[rows, y].astype(np.float64)-np.max(parent_rivals, axis=1),
                          candidate_target_margin=candidate[rows, y].astype(np.float64)-np.max(candidate_rivals, axis=1),
                          label_logit_change=label_delta,
                          nll_directional_derivative_at_zero=expected_delta-label_delta)
        for k in names:
            chunks[k].append(values[k])
        for index in range(stop-offset):
            if offset+index not in (0, n-1):
                continue
            for scores, logs in ((parent[index], before[index]), (candidate[index], after[index])):
                independent_errors.append(abs(scalar_logsumexp(scores)-(float(scores[0])-float(logs[0]))))
        costs["metrics_wall_seconds"] += time.perf_counter()-clock
    arrays = {k: np.concatenate(value) for k, value in chunks.items()}
    report = {"rows": n, "vocabulary": v, "arithmetic_dtype": np.dtype(dt).str,
              "saved_coefficient_dtype": residual.coefficients.dtype.str,
              "argmax_changes": int(np.sum(arrays["parent_argmax"] != arrays["candidate_argmax"])),
              "mean_kl_parent_candidate": float(np.mean(arrays["kl_parent_candidate"])),
              "minimum_row_kl_including_roundoff": float(np.min(arrays["kl_parent_candidate"])),
              "maximum_row_kl": float(np.max(arrays["kl_parent_candidate"])),
              "max_abs_logit_change": float(np.max(arrays["max_abs_logit_change"])),
              "max_logit_change_range": float(np.max(arrays["logit_change_range"])),
              "mean_parent_expected_logit_change": float(np.mean(arrays["parent_expected_logit_change"])),
              "scalar_logsumexp_max_abs_difference": max(independent_errors, default=0.0),
              "streamed_logit_hashes": {k: h.hexdigest() for k, h in hashes.items()},
              "hash_layout": "consecutive row-major batch bytes in declared endpoint dtype, no file headers",
              "full_vocabulary_endpoint_raw_bytes": 2*n*v*np.dtype(dt).itemsize}
    if labels is not None:
        change = arrays["candidate_nll"]-arrays["parent_nll"]
        arrays["labels"] = labels
        arrays["nll_change"] = change
        report.update(parent_mean_nll=float(np.mean(arrays["parent_nll"])),
                      candidate_mean_nll=float(np.mean(arrays["candidate_nll"])), mean_nll_change=float(np.mean(change)),
                      parent_correct=int(np.sum(arrays["parent_argmax"] == labels)),
                      candidate_correct=int(np.sum(arrays["candidate_argmax"] == labels)),
                      parent_min_target_margin=float(np.min(arrays["parent_target_margin"])),
                      candidate_min_target_margin=float(np.min(arrays["candidate_target_margin"])),
                      mean_nll_directional_derivative_at_zero=float(np.mean(arrays["nll_directional_derivative_at_zero"])),
                      rows_with_positive_nll_direction=int(np.sum(arrays["nll_directional_derivative_at_zero"] > 0)))
        if articles is not None:
            changes = np.array([np.mean(change[articles == a]) for a in unique])
            tail = len(unique)//4
            arrays.update(article_index=articles, unique_articles=unique, article_nll_change=changes)
            cvar = float(np.mean(np.sort(changes)[-tail:]))
            report.update(articles=len(unique), worst_quarter_article_cvar_nll_change=cvar,
                          diagnostic_old_quality_gates={"mean_nll_not_increased": report["mean_nll_change"] <= 0,
                                                        "article_cvar_not_increased": cvar <= 0,
                                                        "mean_kl_at_most_0_01": report["mean_kl_parent_candidate"] <= .01})
    costs.update(total_wall_seconds=time.perf_counter()-start_wall, total_cpu_seconds=time.process_time()-start_cpu,
                 raw_hidden_rows=n, head_calls=(n+15)//16,
                 scope="cached-hidden output replay including full head, residual, metrics and streaming hashes; no backbone execution")
    report["cost"] = costs
    return report, arrays
