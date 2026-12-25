"""Supplementary comparison without requiring common gains. No training."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.special import logit

from audit import HERE, ROOT, SPLITS, Reference, dictionaries, load, raw_data, require, sha


GUARD = 1e-8


class Table:
    def __init__(self, ref):
        self.d = ref.d
        self.m = self.d.shape[1]-1
        self.ratio = -np.diff(self.d[1])/np.diff(self.d[0])
        require(np.min(self.ratio) > 0 and np.max(np.diff(self.ratio)) < 0, "ratio monotonicity")
        self.center = (self.d[:, 0]+self.d[:, -1])/2
        self.radius = abs(self.d[:, -1]-self.d[:, 0])/2
        self.max_slope = np.max(np.diff(self.d[0]))*self.m
        self.interpolation_budget = (2+2*self.max_slope/4)*ref.info["table_error_cap"]
        require(self.max_slope < 1.6 and self.interpolation_budget < GUARD/3, "interpolation budget")

    def positive(self, diff, delta, other, mass, split, threshold):
        def value(k, index):
            return diff[index]-np.sum(self.d[:, k]*delta[:, index], axis=0)-threshold

        ids = np.arange(len(diff))
        first = np.zeros(len(diff), dtype=int)
        last = np.full(len(diff), self.m, dtype=int)
        result = value(first, ids) > 0
        n_cross = np.zeros(len(diff), dtype=int)
        sensitive = np.zeros(len(diff), dtype=bool)
        for start, end in ((first, split), (split, last)):
            start_positive = value(start, ids) > 0
            index = np.flatnonzero(start_positive != (value(end, ids) > 0))
            if not len(index):
                continue
            lo, hi = start[index], end[index]
            orientation = start_positive[index]
            while np.max(hi-lo) > 1:
                mid = (lo+hi)//2
                after = (value(mid, index) > 0) != orientation
                lo, hi = np.where(after, lo, mid), np.where(after, mid, hi)
            f0, f1 = value(lo, index), value(hi, index)
            fraction = f0/(f0-f1)
            t = (lo+fraction)/self.m
            require(np.all((t > 0) & (t < 1)), "threshold at domain endpoint")
            cols = self.d[:, lo]+fraction*(self.d[:, hi]-self.d[:, lo])
            s = other[index]-np.sum(mass[:, index]*cols, axis=0)-logit(t)
            result[index] ^= s > 0
            n_cross[index] += 1
            sensitive[index] |= (abs(s) < 1e-9) | (abs(f0-f1) < 1e-13)
        return result, n_cross, sensitive

    def compare(self, ai, aj, mi, mj):
        diff, delta = ai-aj, mi-mj
        middle = diff-self.center@delta
        radius = self.radius@np.abs(delta)
        amb = abs(middle) <= radius+GUARD
        signs = np.sign(middle).astype(int)
        cross = np.zeros(len(diff), dtype=int)
        if amb.any():
            eq = delta[:, amb]
            ratio = np.divide(eq[0], eq[1], out=np.full(len(eq[0]), np.inf), where=eq[1] != 0)
            split = np.searchsorted(-self.ratio, -ratio)
            pos, np_, sp = self.positive(diff[amb], eq, aj[amb], mj[:, amb], split, GUARD)
            neg, nn_, sn = self.positive(diff[amb], eq, aj[amb], mj[:, amb], split, -GUARD)
            require(np.all(np_ <= 2) and np.all(nn_ <= 2), "too many crossings")
            cross[amb] = np_+nn_
            signs[amb] = np.where((pos != neg) | sp | sn, 0, np.where(pos, 1, -1))
        return signs, amb, cross


def evaluate(ref, table, A, H, u, saved, split):
    n, classes = A.shape
    r = np.arange(n)
    mass = H*u[:, None, :]
    count = np.zeros_like(A, dtype=int)
    tournament = np.zeros(n, dtype=int)
    candidates = np.zeros(n, dtype=int)
    lookups = np.zeros(n, dtype=int)
    uncertain = np.zeros(n, dtype=int)
    changed = np.zeros(n, dtype=int)
    history = []
    for j in range(1, classes):
        sign, amb, cross = table.compare(A[r, tournament], A[:, j], mass[:, r, tournament], mass[:, :, j])
        tournament[sign < 0] = j
        candidates += amb
        lookups += cross
        uncertain += sign == 0
    all_candidates, all_lookups, all_uncertain = np.zeros((3, n), dtype=int)
    for i, j in zip(*np.triu_indices(classes, 1)):
        sign, amb, cross = table.compare(A[:, i], A[:, j], mass[:, :, i], mass[:, :, j])
        count[sign > 0, i] += 1
        count[sign < 0, j] += 1
        all_candidates += amb
        all_lookups += cross
        all_uncertain += sign == 0
        history.append((i, j, sign))

    # Only the audit path sees the reference feedback solution and saved scores.
    _, v, z, residual = ref.actual(A, H, u)
    for i, j, sign in history:
        changed += sign != np.sign(z[:, i]-z[:, j])
    stats = {}
    for k, name in enumerate(SPLITS):
        region = split == k
        def total(x):
            return int(np.sum(x[region]))
        stats[name] = dict(rows=int(region.sum()), comparisons=int(region.sum()*(classes-1)),
            tournament_candidates=total(candidates), tournament_crossings=total(lookups),
            tournament_uncertain=total(uncertain), tournament_mismatch=total(tournament != v.argmax(1)),
            saved_mismatch=total(tournament != saved.argmax(1)), all_pairs=int(region.sum()*len(history)),
            all_candidates=total(all_candidates), all_crossings=total(all_lookups),
            all_uncertain=total(all_uncertain), pair_mismatch=total(changed),
            rows_without_unique_winner=total(count.max(1) != classes-1))
    ok = residual < 1e-8 and all(s[key] == 0 for s in stats.values() for key in (
        "tournament_uncertain", "tournament_mismatch", "saved_mismatch", "all_uncertain",
        "pair_mismatch", "rows_without_unique_winner"))
    return dict(shared_gains=bool(np.all(u == u[:, :1])), passed=bool(ok), splits=stats)


def run(folder):
    x, y, split = raw_data(folder)
    fit = split == 0
    ref = Reference()
    table = Table(ref)
    source = load("label_geometry/RESULT.json")
    base = load("geometry_review/RESULT.json")
    require(base["passed"] and base["script_sha256"] == sha(HERE/"audit.py"), "base audit")
    archive = np.load(ROOT/"label_geometry/geometry.npz", allow_pickle=False)
    codes = archive["codes"]
    H, E = ref.H[codes], ref.E[codes]
    results = {}
    for name, X in dictionaries(x, fit, source["centers"]):
        m = X[fit].astype(np.longdouble)
        X = np.column_stack(((X-m.mean(0).astype(float))/m.std(0).astype(float), np.ones(len(x))))
        for arm in ("DIRECT", "DYNAMIC"):
            tag = name+"_"+arm
            u = archive["u_"+tag]
            require(u.min() >= 1/16 and np.max(u.sum(0)) <= 15/16, "triangle")
            A = np.einsum("ij,jk->ik", X, archive["W_"+tag], optimize=False)+ref.ae*E*u[0]
            results[tag] = evaluate(ref, table, A, H, u, archive["v_"+tag], split)
    return dict(schema="hepta.hcsn.order_heterogeneous.v1", script_sha256=sha(Path(__file__)),
                base_audit_sha256=sha(HERE/"RESULT.json"), guard=GUARD, table_size=table.m,
                interpolant_max_E_slope=float(table.max_slope),
                interpolation_budget=table.interpolation_budget, models=results,
                passed=all(x["passed"] for x in results.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("data_dir", type=Path)
    args = parser.parse_args()
    result = run(args.data_dir)
    print(json.dumps(result, indent=2, allow_nan=False))
    if not result["passed"]:
        raise SystemExit(1)
