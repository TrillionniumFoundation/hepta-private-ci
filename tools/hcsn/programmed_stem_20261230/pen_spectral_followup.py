"""Post-diagnostic certificate tightening and targeted radius repair."""
import json
from pathlib import Path
import sys

import numpy as np
import pen_spectral as s

Q, HERE = s.Q, s.HERE


def mixed_proof(i, j, family, h, r, w, vals, budget=1024):
    """Rational convex combinations certify regions missed by a single row.

    Each step adds a same-class row maximizing the score at the current
    prospective witness. Only exact integer inequalities determine the outcome.
    """
    from math import isqrt
    counts = {}
    delta = w[family]-w[j]
    gap = vals[i,family]-vals[i,j]
    chosen = int(np.argmax(gap-r*np.linalg.norm(delta,axis=1)))
    vector = np.zeros(w.shape[1],np.int64)
    g = 0
    for _ in range(budget):
        k = int(family[chosen])
        counts[k] = counts.get(k,0)+1
        vector += delta[chosen]
        g += int(gap[chosen])
        norm_sq = sum(int(v)**2 for v in vector)
        if g > 0 and g*g > r*r*norm_sq:
            return "certified", dict(anchor=i, opponent=j, votes=counts, gap_sum=g,
                                     radius=r, norm_sq=str(norm_sq))
        n = isqrt(norm_sq)
        n += n*n < norm_sq
        step = (-np.sign(vector)*((np.abs(vector)*r)//n) if n else np.zeros_like(vector))
        s.check(int(step@step) <= r*r, "mixed witness outside ball")
        margins = gap+delta@step
        chosen = int(margins.argmax())
        if margins[chosen] < 0:
            return "counterexample", dict(anchor=i, opponent=j, votes=counts,
                        arc_sq=int(step@step), radius_sq=r*r, surplus_num=-int(margins[chosen]),
                        denominator=Q*Q)
    return "undetermined", None


def coverage(m, balls, mixed_search):
    h, radii, foreign = balls
    w = np.rint(m.w*Q).astype(np.int64)
    b = np.rint(m.b*Q).astype(np.int64)
    s.check(abs(b).max() <= 128*Q, "bias range")
    ds = s.squared(w)
    root = s.isqrt(ds)
    ceil = root+(root**2 < ds)
    vals = h@w.T + b*Q
    fixed = vals.diagonal()[:,None]-vals-radii[:,None]*ceil
    fixed[~foreign] = np.iinfo(np.int64).max
    lower = fixed.min(1)
    initial = s.count(lower > 0)
    unresolved, witnesses, protect = [], [], set()
    mixed, rescued = [], []
    for i in np.flatnonzero(lower <= 0):
        rivals = np.flatnonzero(fixed[i] <= 0)
        family = np.flatnonzero(~foreign[i])
        gap = vals[i,family][:,None]-vals[i,rivals][None,:]
        s.check(gap.shape == (len(family), len(rivals)), "competitor layout")
        candidate = gap-radii[i]*ceil[np.ix_(family, rivals)]
        best = candidate.max(axis=0)
        failures = np.flatnonzero(best <= 0)
        lower[i] = min(int(best.min()), int(fixed[i][fixed[i] > 0].min()))
        if not failures.size:
            continue

        witness = None
        for j in rivals[failures]:
            for k in family:
                d = w[j]-w[k]
                length = int(ceil[j,k])
                if not length:
                    continue
                step = np.sign(d)*((np.abs(d)*radii[i])//length)
                s.check(step@step <= radii[i]**2, "witness outside ball")
                score = w@(h[i]+step)+b*Q
                surplus = int(score[j]-score[family].max())
                if surplus > 0:
                    witness = dict(anchor=int(i), opponent=int(j), direction=int(k),
                                   arc_sq=int(step@step), radius_sq=int(radii[i]**2),
                                   surplus_num=surplus, denominator=Q*Q)
                    break
            if witness:
                break
        if witness:
            witnesses.append(witness)
        elif not mixed_search:
            unresolved.append(int(i))
        else:
            uncertainties = []
            for j in rivals[failures]:
                kind, item = mixed_proof(int(i), int(j), family, h, int(radii[i]), w, vals)
                if kind == "certified":
                    mixed.append(item)
                elif kind == "counterexample":
                    witnesses.append(item)
                    witness = item
                    break
                else:
                    uncertainties.append(int(j))
            if not witness and not uncertainties:
                rescued.append(int(i))
                continue
            if not witness:
                unresolved.append(int(i))
        protect.update([int(i), *map(int, rivals[failures])])
    single = s.count(lower > 0)
    certified = single+len(rescued)
    s.check(certified+len(witnesses)+len(unresolved)==len(h), "coverage partition")
    return dict(fixed_owner=initial, single=single, certified=certified, counterexample_count=len(witnesses),
                dual_certificates=mixed, extra_certified=rescued,
                counterexamples=witnesses, unresolved=unresolved), protect


def repair(root, candidate, nearest, balls, mixed_search):
    delta = candidate.w-root.w
    dist = np.linalg.norm(delta,axis=1)
    limited = root.w+delta*np.minimum(1., .4*nearest/np.maximum(1e-30,dist))[:,None]
    current = candidate
    applied, history = set(), []
    for _ in range(1+len(delta)):
        check, required = coverage(current, balls, mixed_search)
        history.append(check)
        more = sorted(required-applied)
        if not more:
            break
        applied.update(more)
        z = current.w.copy()
        z[more] = limited[more]
        current = s.PenHead("paired",z/2,root.labels)
    return current, dict(history=history, selected_rows=len(applied),
                         modified_rows=s.count(np.any(current.w!=candidate.w,axis=1)))


def warnings(old, new, x, y, audio, truth):
    before = x@old.w.T+old.b
    after = x@new.w.T+new.b
    index = before.argmax(1)
    label = old.labels[index]
    result = new.labels[after.argmax(1)]
    flips = label != result
    regressed = flips & (label == y)
    old_wrong = (label == audio) & ~((label == y) & (audio == truth))
    new_wrong = (result == audio) & ~((result == y) & (audio == truth))
    competitor = np.where(old.labels[None,:] != label[:,None], after, -np.inf).max(1)
    alarm = after[np.arange(len(x)),index] <= competitor+1e-12
    s.check(not (flips & ~alarm).any(), "missed switch")
    return dict(alerts=s.count(alarm), flips=s.count(flips),
                alerts_without_flip=s.count(alarm & ~flips),
                missed_flips=s.count(flips & ~alarm), regressions=s.count(regressed),
                new_wrong_proposals=s.count(new_wrong & ~old_wrong))


def run(data, mixed_search):
    first = json.loads((HERE/"PEN_SPECTRAL_RESULTS.json").read_text())
    s.check(first["script"] == s.digest(Path(s.__file__).read_bytes()), "first script changed")
    train, _ = s.read_rows(data,"fit")
    fit = s.encode(train,"paired")
    models, proof = s.replay(train,fit)
    s.check(proof == first["replay"], "trajectory changed")
    root = models[0]
    nearest, balls = s.geometry(root)
    corrected = [root]
    logs = []
    # The entire modification is complete before the panel is loaded.
    for g, m in enumerate(models[1:], 1):
        amended, record = repair(root, m, nearest, balls, mixed_search)
        s.check(record["history"][0]["fixed_owner"] ==
                first["reports"]["original"][g-1]["region"]["certified_balls"], "fixed disagreement")
        corrected.append(amended)
        logs.append(record)
    panel, y = s.read_rows(data,"test")
    x = s.encode(panel, "paired")
    a = json.loads((HERE/"AUDIO_TEST.json").read_text())
    truth = np.repeat(np.arange(10), 2)
    s.check(s.digest(truth.astype("u1").tobytes()) == a["inputs"]["labels_sha256"], "audio labels")
    idx = np.arange(len(y))%20
    audio = np.asarray(a["scores"]["full"]["predictions"])[idx]
    args = fit, x, y, audio, truth[idx], balls
    _, last = s.evaluate(root, *args)
    for i in range(3):
        m = corrected[i+1]
        record = logs[i]
        record["rival_alert_original"] = warnings(models[i], models[i+1], x, y, audio, truth[idx])
        record["repaired_results"], last = s.evaluate(m,*args,previous=last)
        record["candidate_digest"] = m.digest()
    if mixed_search:
        for r in logs:
            s.check(not r["history"][0]["unresolved"], "unclassified original region")
            s.check(r["history"][-1]["certified"] == 810, "repair failed")
    return dict(role="posthoc follow-up, no activation",
                script=s.digest(Path(__file__).read_bytes()),
                protocol=s.digest((HERE/"PEN_SPECTRAL_FOLLOWUP_ZH.md").read_bytes()), generations=logs)


if __name__ == "__main__":
    path = Path(sys.argv[1])
    first = run(path, False)
    second = run(path, True)
    second["before_dual"] = first["generations"]
    print(json.dumps(second, indent=2, allow_nan=False))
