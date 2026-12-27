"""Bounded full-vocabulary evidence; no fitting or model import."""
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import time
import numpy as np
from scipy.special import logsumexp


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_record(value):
    return dict(shape=list(value.shape), dtype=str(value.dtype),
                sha256=hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest())


def exact_words(a, b):
    return (a.shape == b.shape and a.dtype == b.dtype == np.float32
            and np.array_equal(a.view(np.uint32), b.view(np.uint32)))


def safe(value):
    if isinstance(value, dict):
        return {str(k): safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe(v) for v in value]
    if hasattr(value, "tolist"):
        return safe(value.tolist())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite_float": repr(value)}
    return value


def write_new(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(safe(value), stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


@contextmanager
def phase(records, name, runtime=None):
    if name in records:
        raise ValueError("phase replay: " + name)
    before = {} if runtime is None else runtime.counter.copy()
    started, cpu = time.monotonic(), time.process_time()
    record = records[name] = {"complete": False}
    try:
        yield record
        record["complete"] = True
    finally:
        record.update(wall_seconds=time.monotonic()-started,
                      cpu_seconds=time.process_time()-cpu)
        if runtime is not None:
            record["model_counts"] = {k: runtime.counter[k]-v for k, v in before.items()}


def save_npz(root, relative, arrays, budget):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    used = sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
    if used + sum(v.nbytes for v in arrays.values()) + 4*1024**2 > budget:
        raise ValueError("evidence budget would be exceeded")
    records = {k: array_record(v) for k, v in arrays.items()}
    with path.open("xb") as stream:
        np.savez_compressed(stream, **arrays)
        stream.flush()
        os.fsync(stream.fileno())
    with np.load(path, allow_pickle=False) as check:
        if set(check.files) != set(records) or any(array_record(check[k]) != v for k, v in records.items()):
            raise ValueError("NPZ write/readback mismatch")
    return dict(path=relative, bytes=path.stat().st_size, sha256=digest(path), arrays=records)


def log_probabilities(row):
    z = np.asarray(row, dtype=np.float64)
    if z.ndim != 1 or not len(z) or not np.isfinite(z).all():
        raise ValueError("finite nonempty logit row required")
    z = z-z.max()
    return z-logsumexp(z)


def panel_metrics(parent, actual, labels):
    if parent.shape != actual.shape or parent.ndim != 2 or labels.shape != (len(parent),):
        raise ValueError("panel dimensions differ")
    old_nll, new_nll, kl, drift = [], [], [], []
    for old, new, label in zip(parent, actual, labels):
        p, q = log_probabilities(old), log_probabilities(new)
        old_nll.append(float(-p[label]))
        new_nll.append(float(-q[label]))
        kl.append(float(np.sum(np.exp(p)*(p-q))))
        drift.append(float(np.max(np.abs(new.astype(float)-old.astype(float)))))
    delta = np.asarray(new_nll)-old_nll
    return dict(rows=len(labels), parent_nll=old_nll, candidate_nll=new_nll,
        parent_mean_nll=float(np.mean(old_nll)), candidate_mean_nll=float(np.mean(new_nll)),
        nll_changes=delta.tolist(), mean_nll_change=float(delta.mean()),
        max_abs_nll_change=float(np.max(np.abs(delta))), forward_kl=kl,
        mean_forward_kl=float(np.mean(kl)), row_max_logit_drift=drift,
        max_logit_drift=max(drift), parent_top1=parent.argmax(1).tolist(),
        candidate_top1=actual.argmax(1).tolist(),
        top1_changes=int(np.count_nonzero(parent.argmax(1) != actual.argmax(1))),
        full_logits=array_record(actual))


def path_metrics(logits, targets, rho):
    logs = np.asarray([log_probabilities(row)[label] for row, label in zip(logits, targets)])
    value = float(logs.sum())
    probability = math.exp(value)
    return dict(teacher_target_log_probabilities=logs.tolist(),
        teacher_path_log_probability=value, teacher_path_probability=probability,
        strict_path_floor_passed=bool(value >= math.log(rho) and probability >= rho),
        teacher_top1=logits.argmax(1).tolist(), no_probability_tolerance_or_buffer=True)


def compact_actual(parent, actual, writable):
    restored = parent.copy()
    restored[:, writable] = actual[:, writable]
    exact = exact_words(restored, actual)
    return ({"writable_logits": actual[:, writable].copy()} if exact
            else {"full_logits": actual.copy()}), dict(exact_reconstruction=exact,
                actual_full=array_record(actual), reconstructed=array_record(restored))


def parent_statistics(hidden, logits, labels, writable):
    """Preserve covariance features and exact frozen-vocabulary sufficient data."""
    frozen = np.setdiff1d(np.arange(logits.shape[1]), writable)
    selected = logits[:, writable].copy()
    partitions, masses, frozen_winners, frozen_maxima = [], [], [], []
    for row in logits:
        values = row.astype(np.float64)
        partitions.append(float(logsumexp(values)))
        masses.append(float(logsumexp(values[frozen])))
        winner = int(frozen[row[frozen].argmax()])
        frozen_winners.append(winner)
        frozen_maxima.append(row[winner])
    arrays = dict(hidden=hidden.copy(), selected_logits=selected,
        frozen_logmass=np.asarray(masses), log_partition=np.asarray(partitions),
        label_logits=logits[np.arange(len(labels)), labels].copy(), labels=labels.copy(),
        frozen_top1_token=np.asarray(frozen_winners, dtype=np.int64),
        frozen_max_logit=np.asarray(frozen_maxima, dtype=np.float32))
    reconstructed = logsumexp(np.column_stack((selected.astype(float), arrays["frozen_logmass"])), axis=1)
    error = float(np.max(np.abs(reconstructed-arrays["log_partition"])))
    if error > 2e-13:
        raise ValueError("parent partition compression failed")
    return arrays, dict(full_logits=array_record(logits),
        max_abs_partition_compression_error=error,
        raw_full_vocabulary_logits_saved=False,
        scope="F32 selected columns and label logits, F64 partition/frozen mass, F32 hidden, full array hash")


def cache_prediction(cache, name, effective, actual_logits, parent_logits, writable):
    hidden = cache[name+"_hidden"].astype(float)
    old = cache[name+"_writable_logits"].astype(float)
    shift = hidden @ effective
    predicted = old+shift
    error = actual_logits[:, writable].astype(float)-predicted
    partition = logsumexp(np.column_stack((predicted, cache[name+"_frozen_logsumexp"])), axis=1)
    positions = {int(token): i for i, token in enumerate(writable)}
    labels = cache[name+"_labels"]
    label_shift = np.asarray([shift[i, positions[int(y)]] if int(y) in positions else 0.
                              for i, y in enumerate(labels)])
    baseline = cache[name+"_log_partition"]
    nll_delta = partition-baseline-label_shift
    kl = partition-baseline-np.sum(np.exp(old-baseline[:, None])*shift, axis=1)
    return dict(max_abs_actual_minus_prediction=float(np.max(np.abs(error))),
        rms_actual_minus_prediction=float(np.sqrt(np.mean(error**2))),
        effective_update_prediction_sha256=array_record(predicted)["sha256"],
        predicted_nll_changes=nll_delta.tolist(), predicted_mean_nll_change=float(nll_delta.mean()),
        predicted_forward_kl=kl.tolist(),
        max_abs_observed_shift_minus_prediction=float(np.max(np.abs(
            actual_logits[:, writable].astype(float)-parent_logits[:, writable].astype(float)-shift))))
