"""Retrospective replay. All generated controls are transient readout copies."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from pen_cell import PenHead, compile_head, encode, read_rows, self_edit

HERE = Path(__file__).resolve().parent
Q = 1 << 20
ARMS = ("original", "svd", "matched", "radius", "svd_radius")


def check(value, reason):
    if not value:
        raise AssertionError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def count(mask):
    return int(np.count_nonzero(mask))


def distances(m, x):
    center = m.w/2
    scores = x @ m.w.T + m.b
    win = scores.argmax(1)
    d2 = ((x-center[win])**2).sum(1)
    return scores, win, d2


def independent_step(m, x, locked):
    # The strongest other class sets the pseudo-label margin. Direct
    # distances replace the original subtraction of two large scores.
    scores, win, d2 = distances(m, x)
    rival = np.where(m.labels[None, :] != m.labels[win, None], scores, -np.inf).max(1)
    gap = scores[np.arange(len(x)), win]-rival
    use = gap > d2/4
    fitted = []
    for j, prior in enumerate(locked):
        group = x[use & (win == j)]
        fitted.append((4*prior+group.sum(axis=0))/(4+len(group)))
    return np.asarray(fitted), count(use), float(np.min(abs(gap-d2/4)))


def replay(train, fit):
    lock = json.loads((HERE/"PEN_LOCK.json").read_text())
    for name, expected in lock["sources"].items():
        check(digest((HERE/name).read_bytes()) == expected, f"source mismatch {name}")
    expected = lock["heads"]["paired"]
    base = compile_head("paired", True)
    check(base.digest() == expected["authored"], "root mismatch")
    trajectory = [base]
    proof = []
    for generation, edit in enumerate(expected["edits"], 1):
        prev = trajectory[-1]
        candidate, steps = self_edit(base, train, generation)
        check(steps[-1] == edit and edit["accepted"], "centroid history")
        independent, eligible, gap = independent_step(prev, fit, base.w/2)
        discrepancy = float(abs(independent-candidate.w/2).max())
        check(discrepancy <= 1e-12 and eligible == edit["eligible"], "independent edit")
        ids = np.flatnonzero(np.any(prev.w != candidate.w, axis=1))
        restored = candidate.w.copy()
        restored[ids] = prev.w[ids]
        old_key = PenHead("paired", restored/2, prev.labels).digest()
        restored[ids] = candidate.w[ids]
        new_key = PenHead("paired", restored/2, prev.labels).digest()
        check(old_key == edit["parent"] and new_key == edit["candidate"], "rollback mismatch")
        proof.append(dict(generation=generation, undo=old_key, redo=new_key,
                          max_centroid_error=discrepancy, eligible=eligible,
                          min_selection_distance=gap, original_rows_restored=len(ids)))
        trajectory.append(candidate)
    check(len(proof) == 3 and trajectory[-1].digest() == expected["deployed_research_copy"],
          "last readout mismatch")
    return trajectory, proof


def matrix_basis(base):
    u, s, v = np.linalg.svd(base.w, full_matrices=False)
    energy = np.cumsum(s**2)/sum(s**2)
    k = int(np.searchsorted(energy, .90))+1
    return (u[:, :k], v[:k].T), {
        "energy_retained": float(energy[k-1]), "k": k, "head_shape": list(base.w.shape),
        "first_k_plus_one": s[:k+1].tolist(), "energy_below_cut": float(energy[k-2]),
    }


def complement(delta, basis):
    u, v = basis
    low = delta-u@(u.T@delta)
    return low-(low@v)@v.T


def diagnostics(delta, basis):
    u, v = basis
    low = complement(delta, basis)
    dominant = delta-low
    fro = float(np.linalg.norm(delta))
    top = float(np.linalg.norm(dominant))
    residual = abs(fro**2 - top**2 - np.linalg.norm(low)**2)
    check(residual < 1e-8, "nonorthogonal matrix decomposition")
    s = np.linalg.svd(delta, compute_uv=False)
    return dict(fro=fro, spectral_norm=float(s[0]), top_fro=top,
                dominant_energy_share=float((top/fro)**2) if fro else 0.,
                left_norm=float(np.linalg.norm(u.T@delta)), right_norm=float(np.linalg.norm(delta@v)),
                diagonal_motion=np.diag(u.T@delta@v).tolist(),
                row_max_displacement=float(np.linalg.norm(delta, axis=1).max()/2))


def variants(root, m, basis, nearest):
    delta = m.w-root.w
    low = complement(delta, basis)
    ratio = float(np.linalg.norm(low)/np.linalg.norm(delta))

    def clip(d):
        lengths = np.linalg.norm(d, axis=1)
        scale = np.minimum(1., (.4*nearest)/np.maximum(1e-30, lengths))
        return d*scale[:,None]

    edits = [delta, low, ratio*delta, clip(delta), clip(low)]
    for arm, change in zip(ARMS, edits, strict=True):
        yield arm, m if arm == "original" else PenHead("paired", (root.w+change)/2, root.labels)


def squared(a):
    check(a.dtype == np.int64 and a.shape[1] == 192 and abs(a).max() <= 8*Q, "integer profile")
    gram = a@a.T
    d = gram.diagonal()
    result = d[:, None]+d[None, :]-2*gram
    check(result.min() >= 0, "distance")
    return result


def isqrt(n):
    # The floating estimate is corrected and the exact integer certificate
    # is tested before it is used in a margin.
    s = np.sqrt(n).astype(np.int64)
    s -= (s*s > n)
    s += ((s+1)*(s+1) <= n)
    check(np.all((s*s <= n) & (n < (s+1)*(s+1))), "sqrt certificate")
    return s


def geometry(base):
    centers = base.w/2
    foreign = base.labels[:, None] != base.labels[None, :]
    gram = centers@centers.T
    d = gram.diagonal()
    nearest = np.sqrt(np.where(foreign, d[:, None]+d[None, :]-2*gram, np.inf).min(1))
    anchor = np.rint(centers*Q).astype(np.int64)
    ds = squared(anchor)
    ds[~foreign] = np.iinfo(np.int64).max
    radii = isqrt(ds.min(1))//4
    check(radii.min() > 0 and radii.max() < 4*Q, "radius range")
    return nearest, (anchor, radii, foreign)


def certificate(m, geometry_data):
    h, radii, foreign = geometry_data
    qweights = np.rint(m.w*Q).astype(np.int64)
    qbias = np.rint(m.b*Q).astype(np.int64)
    check(abs(qbias).max() <= 128*Q, "bias profile")
    d2 = squared(qweights)
    floor = isqrt(d2)
    ceiling = floor+(floor*floor < d2)
    vals = h@qweights.T + qbias*Q
    anchor_gap = vals.diagonal()[:, None]-vals
    lower = anchor_gap - radii[:, None]*ceiling
    lower[~foreign] = np.iinfo(np.int64).max
    individual = lower.min(1)
    weakest = int(individual.argmin())
    return dict(certified_balls=count(individual > 0),
                quantized_anchor_correct=count(m.labels[vals.argmax(1)] == m.labels),
                worst_anchor=weakest, strongest_competitor=int(lower[weakest].argmin()),
                worst_numerator=int(individual.min()), denominator=Q*Q,
                worst_margin=float(individual.min()/(Q*Q)),
                median_margin=float(np.median(individual)/(Q*Q)))


def evaluate(m, fit, x, y, audio, truth, balls, previous=None):
    scores, win, d2 = distances(m, x)
    _, _, train_distance = distances(m, fit)
    predicted = m.labels[win]
    good = predicted == y
    byclass = np.column_stack([scores[:,m.labels==k].max(axis=1) for k in range(10)])
    top2 = np.partition(byclass, -2, axis=1)[:, -2:]
    margin = top2[:,1]-top2[:,0]
    compatible = predicted == audio
    wrong = compatible & ~(good & (audio == truth))
    plus = (predicted+audio)%10 == (y+truth)%10
    minus = (predicted-audio)%10 == (y-truth)%10
    detail = dict(fit_mean_distance2=float(train_distance.mean()), test_mean_distance2=float(d2.mean()),
                  min_margin=float(margin.min()), median_margin=float(np.median(margin)),
                  pen_correct=count(good), plus=count(plus), minus=count(minus),
                  equality_correct=count(compatible == (y == truth)),
                  proposals=count(compatible), wrong_proposals=count(wrong),
                  predictions=digest(predicted.astype("u1").tobytes()),
                  region=certificate(m, balls))
    context = (predicted, good, plus, minus, wrong, margin)
    if previous is not None:
        pred0, good0, plus0, minus0, wrong0, old_margin = previous
        changed = pred0 != predicted
        detail.update(flips=count(changed), pen_recovered=count(~good0 & good),
                      pen_regressed=count(good0 & ~good), plus_regressed=count(plus0 & ~plus),
                      minus_regressed=count(minus0 & ~minus), new_wrong_proposals=count(~wrong0 & wrong),
                      removed_wrong_proposals=count(wrong0 & ~wrong),
                      old_median_margin_flips=float(np.median(old_margin[changed])) if changed.any() else None,
                      old_median_margin_stable=float(np.median(old_margin[~changed])))
    return detail, context


def alerts(x, prev, current, ctx0, ctx, basis):
    w = current.w-prev.w
    db = current.b-prev.b
    pred0, good0, _, _, wrong0, gap = ctx0
    pred, good, _, _, wrong, _ = ctx
    flip = pred != pred0
    bad = good0 & ~good
    new_wrong = ~wrong0 & wrong
    out = {}
    for name, step in (("dominant_plus_bias", w-complement(w,basis)), ("complete", w)):
        change = x@step.T+db
        alert = np.ptp(change, axis=1) >= gap-1e-12
        out[name] = dict(alerts=count(alert), flip_misses=count(flip & ~alert),
                         regression_misses=count(bad & ~alert),
                         new_wrong_misses=count(new_wrong & ~alert),
                         alerts_without_flip=count(alert & ~flip))
    check(not out["complete"]["flip_misses"], "false certificate")
    return out


def run(data):
    train, _ = read_rows(data, "fit")
    fit = encode(train, "paired")
    trajectory, proof = replay(train, fit)
    root = trajectory[0]
    basis, meta = matrix_basis(root)
    nearest, balls = geometry(root)
    panel, y = read_rows(data, "test")
    x = encode(panel, "paired")
    a = json.loads((HERE/"AUDIO_TEST.json").read_text())
    truth = np.repeat(np.arange(10), 2)
    check(digest(truth.astype("u1").tobytes()) == a["inputs"]["labels_sha256"], "FSDD label order")
    idx = np.arange(len(y))%20
    audio = np.asarray(a["scores"]["full"]["predictions"])[idx]
    args = fit, x, y, audio, truth[idx], balls
    first, baseline = evaluate(root, *args)
    check(first["region"]["certified_balls"] == 810, "original ball certificate")
    traces = {"root": first}
    for name in ARMS:
        traces[name] = []
    previous = dict.fromkeys(ARMS, baseline)
    for g, m in enumerate(trajectory[1:], 1):
        for name, candidate in variants(root, m, basis, nearest):
            item, ctx = evaluate(candidate, *args, previous=previous[name])
            item["generation"] = g
            item["from_root"] = diagnostics(candidate.w-root.w, basis)
            if name == "original":
                item["increment"] = diagnostics(m.w-trajectory[g-1].w, basis)
                item["warnings"] = alerts(x, trajectory[g-1], m, previous[name], ctx, basis)
            if name == "svd":
                check(item["from_root"]["top_fro"] < 1e-10, "SVD leakage")
            if name in ("radius", "svd_radius"):
                check(item["region"]["certified_balls"] == 810, "protected radius")
            traces[name].append(item)
            previous[name] = ctx
    ref = json.loads((HERE/"ORGAN_TEST.json").read_text())
    last = traces["original"][-1]
    for control, value in (("plus","plus"),("minus_posthoc","minus"),("pen_correct","pen_correct"),
                           ("equal_decision_correct","equality_correct"),("wrong_proposals","wrong_proposals")):
        check(last[value] == ref[control], "organ fidelity")
    check(last["predictions"] == json.loads((HERE/"PEN_TEST.json").read_text())
          ["results"]["paired"]["prediction_sha256"], "original predictions")
    return dict(role="post-hoc, no model adoption", script=digest(Path(__file__).read_bytes()),
                protocol=digest((HERE/"PEN_SPECTRAL_PROTOCOL_ZH.md").read_bytes()), basis=meta,
                shape=dict(anchors=810, dimensions=192, fit=len(fit), test=len(x), repeated_voice_rows=20),
                ball_radii=dict(min=float(min(balls[1])/Q), max=float(max(balls[1])/Q)),
                replay=proof, reports=traces)


if __name__ == "__main__":
    config = argparse.ArgumentParser(description=__doc__)
    config.add_argument("data", type=Path)
    print(json.dumps(run(config.parse_args().data), indent=2, allow_nan=False))
