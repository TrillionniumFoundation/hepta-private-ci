"""Posterior stability certificates from archived dense reports, plus a zero-input diagnostic."""
from pathlib import Path
import argparse
import json
import numpy as np

from audit import (HERE, ROOT, PRE, F, check, digest, panel, smoke, by_length, compact,
                   dense, spans, decisions, metrics, mx)
from hia_theta import ThetaMemory

TOL = 1.e-10


def guarded(predictions, zero):
    """Conservative decision-only ablation. It uses no target labels."""
    y = predictions.copy()
    y[:, zero] = -1
    return y


def padded_reference(x, group):
    """Original arm's full-batch schedule to verify grouping by length."""
    n = len(group[0])
    theta = ThetaMemory(backend="hia48")
    peak, total = np.full((n, 7), -np.inf), np.zeros((n, 7))
    for t, (s, idx) in enumerate(spans(group)):
        a = np.full((n, 8), .5)
        a[idx, :7] += x[s].astype(float)/8
        z = theta.step(a, 1.)[idx]
        y = (.81*x[s]+.19*(8*(z[:, :7]-z[:, 7:])))*(1+.08*np.exp(-t/4))
        peak[idx] = np.maximum(peak[idx], y)
        total[idx] += y
    return .72*peak+.28*total, theta.native_calls


def certificate(pool, suppress, radius):
    """Perturbation of every component <=radius keeps a strict winner under both heads."""
    # Extra 1e-12 covers subtraction of nearby reported scalars, for this small finite panel.
    lo = radius+1.e-12
    out = {}
    for tag in ("parent", "both"):
        q = pool.copy()
        if tag == "both":
            q[suppress, 5] = 0.
        z = np.sort(q, axis=1)
        peak, gap = z[:, -1], z[:, -1]-z[:, -2]
        certified = (peak > lo+TOL) & (gap > 2*lo+TOL)
        out[tag] = dict(winner_certified=int(certified.sum()), unresolved=int((~certified).sum()),
                        max_gap_unresolved=float(np.max(gap[~certified], initial=0.)))
    return out


def score_floor(pool, mask, labels, baseline, zero):
    """Necessary, possibly unattainable perturbation to fix a currently wrong class."""
    out = {}
    for j, (part, goal) in enumerate((("parent", 658), ("both", 660))):
        q = pool.copy()
        locked = np.zeros(len(q), dtype=bool)
        if j:
            q[mask, 5] = 0.
            locked = mask & (labels == 5)
        wrong = baseline[j] != labels
        deficit = q.max(axis=1)-q[np.arange(len(labels)), labels]
        floor = np.maximum(deficit/2-1.e-12, 0.)
        reachable = np.sort(floor[wrong & ~locked & ~zero])
        needed = goal-int((~wrong).sum())
        optimistic = max(needed-int((wrong & zero).sum()), 0)
        check(len(reachable) >= needed > 0, "goal range")
        out[part] = dict(current=int((~wrong).sum()), first_passing_count=goal,
                         gains_needed=needed, structurally_suppressed_true_class=int(locked.sum()),
                         minimum_for_first_nonzero=float(reachable[0]),
                         minimum_for_gate_if_zero_abstains=float(reachable[needed-1]),
                         minimum_for_gate_if_zeros_can_all_win=float(reachable[optimistic-1]) if optimistic else 0.)
    return out


def compare(pool, mask, baseline, files):
    info = {}
    for file in files:
        report = json.loads(file.read_bytes())
        check(report["code"]["run.py"] == PRE["run_sha256"], "expected first frozen report")
        check(report["n"] == len(pool) and report["words"] == 6414, "report panel count")
        key = report["preset"]
        check(key not in info, "repeated report")
        rad = report["maximum_pooled_delta"]
        obj = certificate(pool, mask, rad)
        for j, part in enumerate(("parent", "both")):
            c = report["results"]["compact"][part]
            d = report["results"]["dense"][part]
            check(digest(baseline[j].tobytes()) == c["hash"], "compact decision identity")
            check(d["different_from_compact"] <= obj[part]["unresolved"], "certificate contradicts report")
            obj[part].update(changed=d["different_from_compact"], correct=d["correct"],
                             abstain=d["abstentions"], agreement_digest=d["hash"] == c["hash"])
        obj.update(source=digest(file.read_bytes()), pooled_radius=rad,
                   token_radius=report["maximum_token_delta"],
                   max_drive_error=report["forward"]["max_drive_error"],
                   verified_by_original=report["forward"]["verified"],
                   changed_scalars=report["model"]["changed"], parameters=report["model"]["parameters"])
        info[key] = obj
    check(set(info) == {"smoke", "0.1B", "0.5B", "1B"}, "need all four first reports")
    return info


def zeros(w, x, groups, labels, mask, baseline):
    unknown = np.ones(len(labels), dtype=bool)
    for s, idx in spans(groups):
        unknown[idx] &= ~x[s, :7].any(1)
    z, _, _ = dense(w, x, groups, "repaired")
    pool, _ = by_length(z, groups)
    y = decisions(pool, mask)
    fix = guarded(y, unknown)
    artificial = [np.arange(len(groups)-t) for t in range(len(groups))]
    xx = np.zeros((sum(map(len, artificial)), 32), F)
    xx[:, 7:14] = 1
    zz, _, _ = dense(w, xx, artificial, "repaired")
    yy, _ = by_length(zz, artificial)
    before = decisions(yy, np.zeros(len(artificial), dtype=bool))
    after = guarded(before, np.ones(len(artificial), dtype=bool))
    check((after == -1).all(), "zero abstention gate")
    return dict(count=int(unknown.sum()), validation_before=metrics(labels, y, baseline, unknown),
                validation_after=metrics(labels, fix, baseline, unknown),
                nonzero_affected=int((y[:, ~unknown] != fix[:, ~unknown]).sum()),
                artificial_lengths=len(groups), accepted_before=int((before[0]>=0).sum()),
                accepted_after=int((after[0]>=0).sum()), artificial_max_score=mx(yy))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("data", type=Path)
    parser.add_argument("reports", type=Path, nargs=4)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    w, _, _ = smoke(args.repo)
    x, groups, labels, mask = panel(args.data)
    token = compact(x, groups, "original")
    packed, calls = by_length(token, groups)
    whole, ref_calls = padded_reference(token, groups)
    check(packed.tobytes() == whole.tobytes(), "unpadded pooling differs")
    p = decisions(packed, mask)
    zero = np.ones(len(labels), dtype=bool)
    for s, g in spans(groups):
        zero[g] &= ~x[s, :7].any(1)
    check(np.all(~(p[:, ~zero] < 0)) and np.all(p[:, zero] == -1), "unresolved partition")
    report = dict(program=digest(Path(__file__).read_bytes()), audit=digest((HERE/"audit.py").read_bytes()),
                  improvement_floor=score_floor(packed, mask, labels, p, zero),
                  comparison=compare(packed, mask, p, args.reports),
                  compact_pooling=dict(compared=whole.size, difference=mx(packed-whole),
                                       padded=ref_calls, grouped=calls),
                  smoke_zero=zeros(w, x, groups, labels, mask, p))
    text = json.dumps(report, sort_keys=True, allow_nan=False, indent=2)+"\n"
    if args.save:
        with args.save.open("x") as f:
            f.write(text)
    else:
        check((HERE/"MARGINS.json").read_text() == text, "replay")
    print("Verified posterior decision margins, grouped HIA and zero-evidence abstention.")


if __name__ == "__main__":
    main()
