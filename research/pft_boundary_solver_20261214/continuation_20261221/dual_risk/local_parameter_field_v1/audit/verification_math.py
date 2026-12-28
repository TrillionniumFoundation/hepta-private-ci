"""Independent local-field evidence mathematics; no model or fitting imports."""
import math
import numpy as np


def same_words(left, right):
    a, b = np.asarray(left), np.asarray(right)
    return a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes()


def logsumexp_rows(values):
    z = np.asarray(values, dtype=np.float64)
    if z.ndim != 2 or not z.shape[1] or not np.isfinite(z).all():
        raise ValueError("finite nonempty logit matrix required")
    maximum = z.max(axis=1)
    return maximum + np.log(np.exp(z-maximum[:, None]).sum(axis=1))


def grouped_metrics(stats, actual_selected, writable):
    """Complete-vocabulary metrics when every frozen logit is unchanged."""
    w = np.asarray(writable)
    old = np.asarray(stats["selected_logits"])
    new = np.asarray(actual_selected)
    labels = np.asarray(stats["labels"])
    frozen = np.asarray(stats["frozen_logmass"], dtype=np.float64)
    outside_max = np.asarray(stats["frozen_max_logit"])
    outside_id = np.asarray(stats["frozen_top1_token"])
    true_logits = np.asarray(stats["label_logits"])
    n, k = old.shape
    if (old.dtype != np.float32 or new.dtype != np.float32 or new.shape != old.shape
            or w.shape != (k,) or w.dtype.kind not in "iu"
            or not np.all(w[1:] > w[:-1]) or np.any(w < 0) or np.any(w >= 50304)
            or labels.shape != (n,) or labels.dtype.kind not in "iu"
            or any(np.asarray(x).shape != (n,) for x in
                   (frozen, outside_max, outside_id, true_logits))
            or not all(np.isfinite(x).all() for x in (old, new, frozen, outside_max, true_logits))
            or outside_id.dtype.kind not in "iu" or np.any(outside_id < 0)
            or np.any(outside_id >= 50304) or np.isin(outside_id, w).any()
            or np.any(labels < 0) or np.any(labels >= 50304)):
        raise ValueError("invalid grouped full-vocabulary evidence")
    old64, new64 = old.astype(np.float64), new.astype(np.float64)
    zo = logsumexp_rows(np.column_stack((old64, frozen)))
    zn = logsumexp_rows(np.column_stack((new64, frozen)))
    lookup = {int(token): j for j, token in enumerate(w)}
    new_labels = true_logits.astype(np.float64).copy()
    inside = np.zeros(n, dtype=bool)
    for i, label in enumerate(labels):
        j = lookup.get(int(label))
        if j is not None:
            inside[i] = True
            if not same_words(old[i:i+1, j], true_logits[i:i+1]):
                raise ValueError("writable label logit differs from selected parent column")
            new_labels[i] = new64[i, j]
    old_nll = zo-true_logits.astype(np.float64)
    new_nll = zn-new_labels
    change = new_nll-old_nll
    delta = new64-old64
    kl = zn-zo-(np.exp(old64-zo[:, None])*delta).sum(axis=1)

    def winners(selected):
        result = np.empty(n, dtype=np.int64)
        for i, row in enumerate(selected):
            maximum = row.max()
            token = int(w[np.flatnonzero(row == maximum)[0]])
            if outside_max[i] > maximum:
                token = int(outside_id[i])
            elif outside_max[i] == maximum:
                token = min(token, int(outside_id[i]))
            result[i] = token
        return result

    before, after = winners(old), winners(new)
    drift = np.max(np.abs(delta), axis=1)
    return dict(rows=n, outside_writable=int((~inside).sum()),
        parent_nll=old_nll, candidate_nll=new_nll, nll_changes=change,
        parent_mean_nll=float(old_nll.mean()), candidate_mean_nll=float(new_nll.mean()),
        mean_nll_change=float(change.mean()), max_abs_nll_change=float(np.abs(change).max()),
        forward_kl=kl, mean_forward_kl=float(kl.mean()),
        row_max_logit_drift=drift, max_logit_drift=float(drift.max()),
        parent_top1=before, candidate_top1=after,
        top1_changes=int(np.count_nonzero(before != after)),
        actual_logit_risk=float(np.sum(delta*delta)/(2*n)),
        grouped_parent_log_partition=zo, actual_log_partition=zn)


def replay_field(hidden, parent_selected, writable, candidate):
    """Recompute the specified field directly, without importing its implementation."""
    h = np.asarray(hidden)
    old = np.asarray(parent_selected)
    centers = np.asarray(candidate["centers"])
    radius = np.asarray(candidate["radii2"])
    amplitudes = np.asarray(candidate["amplitudes"])
    labels = np.asarray(candidate["labels"])
    w = np.asarray(writable)
    if (h.ndim != 2 or h.dtype != np.float32 or centers.ndim != 2
            or centers.dtype != np.float32 or h.shape[1] != centers.shape[1]
            or old.dtype != np.float32 or old.shape != (len(h), len(w))
            or radius.shape != (len(centers),) or amplitudes.shape != radius.shape
            or labels.shape != radius.shape or labels.dtype.kind not in "iu"
            or not np.all(radius > 0) or not np.all(amplitudes >= 0)
            or not all(np.isfinite(x).all() for x in (h, old, centers, radius, amplitudes))
            or len(np.unique(w)) != len(w) or not np.isin(labels, w).all()):
        raise ValueError("field replay dimensions, types or values differ")
    c = centers.astype(np.float64)
    q = np.sum(c*c, axis=1, dtype=np.float64)
    if not np.all(q > 0):
        raise ValueError("zero center")
    d2 = np.empty((len(h), len(c)), dtype=np.float64)
    ratio = np.empty_like(d2)
    for i, row in enumerate(h.astype(np.float64)):
        for j, center in enumerate(c):
            difference = row-center
            d2[i, j] = np.sum(difference*difference, dtype=np.float64)
            ratio[i, j] = np.sum(row*center, dtype=np.float64)/q[j]
    active = d2 < radius[None, :]
    if np.any(active.sum(axis=1) > 1):
        raise ValueError("overlapping supports in observed rows")
    gates = np.zeros_like(d2)
    for i, j in zip(*np.nonzero(active)):
        t = np.float64(1)-d2[i, j]/radius[j]
        gates[i, j] = t*t
    correction = (gates*amplitudes[None, :])*ratio
    if not np.isfinite(correction).all():
        raise ValueError("nonfinite field correction")
    lookup = {int(token): j for j, token in enumerate(w)}
    prediction = old.copy()
    shift = np.zeros(old.shape, dtype=np.float64)
    for i, j in zip(*np.nonzero(active)):
        col = lookup[int(labels[j])]
        shift[i, col] = correction[i, j]
        prediction[i, col] = np.float32(np.float64(old[i, col])+correction[i, j])
    if not np.isfinite(prediction).all():
        raise ValueError("nonfinite field F32 output")
    return dict(distances2=d2, active=active, gates=gates, correction=correction,
                ratios=ratio, predicted_selected=prediction, predicted_shift=shift,
                predicted_logit_risk=float(np.sum(shift*shift)/(2*len(h))))


def strict_path(teacher_metrics, rho):
    losses = np.asarray(teacher_metrics["candidate_nll"], dtype=np.float64)
    log_probability = -float(losses.sum())
    probability = math.exp(log_probability)
    return dict(teacher_path_log_probability=log_probability,
                teacher_path_probability=probability,
                passed=bool(log_probability >= math.log(rho) and probability >= rho))


def verify_generation(prompt, flat, offsets, generated, argmax_tokens,
                      stop_reason, targets, max_steps=33, eos=0):
    """Check saved free-running prefixes and outputs; target is only a final score."""
    prompt, flat, offsets, generated, argmax_tokens, targets = [
        np.asarray(x) for x in (prompt, flat, offsets, generated, argmax_tokens, targets)]
    n = len(generated)
    valid = (all(x.ndim == 1 and x.dtype.kind in "iu"
                 for x in (prompt, flat, offsets, generated, argmax_tokens, targets))
             and 1 <= n <= max_steps and offsets.shape == (n+1,)
             and argmax_tokens.shape == (n,) and offsets[0] == 0
             and offsets[-1] == len(flat) and np.all(offsets[1:] >= offsets[:-1]))
    if not valid:
        raise ValueError("invalid autoregressive trace shape or prefix offsets")
    prefixes = []
    for i in range(n):
        context = flat[int(offsets[i]):int(offsets[i+1])]
        prefixes.append(bool(np.array_equal(context, np.concatenate((prompt, generated[:i])))))
    emitted = bool(np.array_equal(generated, argmax_tokens))
    no_earlier_eos = bool(not np.any(generated[:-1] == eos))
    termination = bool((generated[-1] == eos and stop_reason == "eos")
        or (generated[-1] != eos and n == max_steps and stop_reason == "max_steps"))
    return dict(prefixes_are_actual_generated=prefixes, emitted_argmax=emitted,
        no_earlier_eos=no_earlier_eos, termination_valid=termination,
        trace_valid=all(prefixes) and emitted and no_earlier_eos and termination,
        exact_sequence_including_eos=bool(np.array_equal(generated, targets)
                                         and len(targets) and targets[-1] == eos),
        steps=n, input_tokens=int(sum(int(offsets[i+1]-offsets[i]) for i in range(n))),
        generated_tokens=generated.tolist())
