"""Independent serial retraining and support diagnostics. Outputs contain no individual masks."""
import numpy as np
from scipy.linalg import cho_factor, cho_solve

import hybrid as h
from ..hidden_clustering import reference as code
from ..hidden_aggregate import reference as old
from ..hidden_federated import verify
from ..hidden_fit import projection as p
from . import batch


def positive_min(array):
    return int(array[array > 0].min())


def history(x, y, owner, seed):
    labels = y.argmax(axis=1)
    raw, kept, member = old.assignments(x, y, owner, seed)
    ids = np.flatnonzero(owner == 0)
    sequence = batch.sequence(raw[ids], labels[ids])
    checkpoints = batch.checkpoints(sequence)
    initial = batch.support(raw, labels, owner)
    last = owner != 0
    reduced = batch.support(raw[last], labels[last], owner[last])
    selected = np.ones(len(x), bool)
    segment = np.zeros(len(x), int)
    cohort = (labels*4+owner)*3+member
    totals, check_masks = [], []
    for step in range(len(sequence)+1):
        if step:
            dropped = ids[sequence[step-1]]
            if not np.all(selected[dropped] & kept[dropped]) or len(np.unique(cohort[dropped])) != 1:
                raise ArithmeticError("nonlocal or mixed batch")
            selected[dropped] = False
            segment[dropped] = step
        # Recompute the original grouping from current surviving rows, with no old assignments.
        eligible, codes = regroup(raw[selected], labels[selected], owner[selected])
        if not np.array_equal(eligible, kept[selected]) or not np.array_equal(
                codes[eligible], member[selected][eligible]):
            raise ArithmeticError("survivor drift")
        totals.append(np.bincount(cohort[selected & kept], minlength=120))
        if step in checkpoints:
            check_masks.append(selected & kept)
    if not np.array_equal(check_masks[-1], last & kept):
        raise ArithmeticError("owner removal mismatch")
    counts = np.stack(totals)
    differences = counts[:, None]-counts[None, :]
    intervals = differences[np.triu_indices(len(counts), 1)]
    if (intervals < 0).any() or not np.all((intervals > 0).sum(axis=1) >= 1):
        raise ArithmeticError("nonmonotone or empty interval")
    joint = old.sizes((cohort*len(counts)+segment)[kept])
    single = np.ones(len(x), bool)
    single[ids[sequence[0].min()]] = False
    # The request always points to the first eligible row.
    if np.flatnonzero(kept & (owner == 0))[0] != np.flatnonzero(~single)[0]:
        raise ArithmeticError("request changed")
    _, eligible, assignment = old.assignments(x[single], y[single], owner[single], seed)
    private = old.solve(x[single][eligible], y[single][eligible], assignment[eligible], seed)[0]
    log = dict(joined=initial, reduced=reduced, stages=list(checkpoints),
               removed=[int(kept.sum()-s.sum()) for s in check_masks],
               all_batches=np.bincount(list(map(len, sequence)), minlength=16)[8:].tolist(),
               pairs=len(intervals), support_min=positive_min(counts),
               interval_min=positive_min(intervals), joint=joint)
    return member, check_masks, log, private, single.nonzero()[0][eligible]


def regroup(raw, labels, owner):
    key = labels*4+owner
    eligible = np.bincount(key, minlength=40)[key] >= 8
    codes = raw.copy()
    for index in np.unique(key[eligible]):
        where = key == index
        frequencies = np.bincount(raw[where], minlength=3)
        small = where & (frequencies[raw] < 8)
        codes[small] = frequencies.argmax()
    return eligible, codes


def profile(x, y, member, seed):
    """48 rounds with a fresh right hand side. The 49th has no next cross matrix."""
    sign = code.public_code(y, member, seed)
    lo, hi = p.bounds(sign)
    current = sign
    factor = cho_factor(x.T @ x+np.eye(x.shape[1]), lower=True)
    best = np.inf
    support, codes, path = [], [], []
    for step in range(49):
        b = cho_solve(factor, x.T @ current)
        pre = x @ b
        current = np.clip(pre, lo, hi)
        if step < 48:
            active = current != pre
            support.append(active.sum(axis=0))
            codes.append(np.packbits(active, axis=1))
            path.append(b)
        if step in p.ROUNDS:
            for alpha in p.SCALES:
                scaled = alpha*b
                hidden = h.hidden(x, scaled)
                head = h.readout(hidden, y)
                value = h.loss(hidden, y, scaled, head)
                if value < best:
                    answer, choice, best = (scaled, head), [step, alpha], value
    counts = np.asarray(support)
    signature = np.ascontiguousarray(np.hstack(codes))
    _, freq = np.unique(signature.view(np.dtype((np.void, signature.shape[1]))), return_counts=True)
    summary = dict(min_per_round=counts.min(axis=1).tolist(), below_eight=int((counts < 8).sum()),
                   joint_bins=len(freq), joint_min=int(freq.min()), joint_singleton=int((freq == 1).sum()))
    return answer, choice, best, summary, path


def changed_targets(first, later, x, y, member, seed):
    lower, upper = p.bounds(code.public_code(y, member, seed))
    result = []
    for u, v in zip(first, later, strict=True):
        a = np.clip(x @ u, lower, upper)
        b = np.clip(x @ v, lower, upper)
        result.append(int((np.abs(a-b) > 1e-10).any(axis=1).sum()))
    return result


def assess(x, y, owners, outputs):
    logs, private_models = {}, {}
    reference = [{} for _ in outputs]
    for seed in h.SEEDS:
        member, masks, log, private, single = history(x, y, owners, seed)
        logs[str(seed)], private_models[seed] = log, private
        for stage, (keep, (models, receipts)) in enumerate(zip(masks, outputs, strict=True)):
            entry = receipts[str(seed)]
            actual = models[seed]
            expected, choice, loss, summary, path = profile(x[keep], y[keep], member[keep], seed)
            reference[stage][seed] = expected
            if stage == 0:
                original_path = path
            else:
                summary["changed_survivors"] = changed_targets(original_path, path, x[keep], y[keep],
                                                                member[keep], seed)
            if entry["rows"] != keep.sum():
                raise ArithmeticError("bad population")
            parameter = max(verify.maximum(v, w) for v, w in zip(actual, expected, strict=True))
            gap = max(abs(loss-entry["objective"]), abs(loss-old.loss(actual, x[keep], y[keep])))
            entry.update(diagnostic=summary, common_loss=old.loss(actual, x[single], y[single]),
                         parameter=parameter, gap=gap, same_choice=entry["choice"] == choice,
                         passed=parameter < 1e-7 and gap < 1e-9 and entry["choice"] == choice)
        log["single_loss"] = old.loss(private, x[single], y[single])
    return logs, reference, private_models


def evaluate(panel, models, refs, single, old_scores, phase):
    x, labels, groups = panel
    pred = np.stack([old.predict(x, models[s]) for s in h.SEEDS])
    serial = np.stack([old.predict(x, refs[s]) for s in h.SEEDS])
    private = np.stack([old.predict(x, single[s]) for s in h.SEEDS])
    def values(answers):
        arr = np.column_stack([(answers[:, g] == labels[g]).mean(axis=1) for g in groups])
        return float(arr.mean(axis=0).mean()), arr.mean(axis=1).tolist()
    macro, seeds = values(pred)
    baseline, private_seeds = values(private)
    if private_seeds != old_scores["remove_one"]["by_seed"] or baseline != old_scores["remove_one"]["macro"]:
        raise ArithmeticError("single-row reference drift")
    if phase in (0, 4) and (macro != old_scores["guarded"]["macro"]
                            or seeds != old_scores["guarded"]["by_seed"]
                            or int((pred != private).sum()) != old_scores["guarded"]["changes_remove_one"]):
        raise ArithmeticError("old reference drift")
    return dict(rows=len(labels), macro=macro, by_seed=seeds, one=baseline,
                delta_one=macro-baseline, changes_one=int((pred != private).sum()),
                serial_changes=int((pred != serial).sum()))
