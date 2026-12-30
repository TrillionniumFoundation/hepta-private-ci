"""Additional post hoc control: match movement after clipping and actual ready inversion."""
import argparse
import sys
from pathlib import Path
import json

sys.dont_write_bytecode = True
import numpy as np

import lineage as l


def centered(x):
    return x - l.shift(x)


def match(p, direction, norm):
    # Bisection only needs a sign-changing bracket and continuity.
    lo, hi = 0.0, 1.0
    def probe(t):
        unbounded = p+t*direction
        bounded = np.clip(unbounded, -1, 1)
        gap = float(np.linalg.norm(centered(bounded-p)))-norm
        return gap, bounded, int((abs(unbounded)>1).sum())
    for _ in range(12):
        if probe(hi)[0] >= 0:
            break
        hi *= 2
    l.check(probe(hi)[0] >= 0, "no bracket")
    for _ in range(64):
        mid = .5*(lo+hi)
        if probe(mid)[0] < 0:
            lo = mid
        else:
            hi = mid
    gap, bounded, hits = probe(hi)
    l.check(abs(gap) < 1e-11 and abs(bounded).max() <= 1, "projection")
    cosine = float((centered(bounded-p)*direction).sum() / norm**2)
    return bounded, {"scale": hi, "projected_coordinates": hits, "cosine_to_requested": cosine}


def infer(machine, head, p, xy, mask, base, norm):
    # Write a valid ready message without changing unrelated parent coordinates.
    c = head.w/2
    replacement = l.encode(xy, "paired")
    c[mask[:, None] & l.VISIBLE[None, :]] = replacement[mask[:, None] & l.VISIBLE[None, :]]
    bound_head = l.PenHead("paired", c, head.labels)
    z, report = l.recover(bound_head)
    diff = float(np.max(np.abs(z-xy)))
    actual = float(np.linalg.norm(centered(z-p)))
    l.check(report["clipped"] == 0 and diff < 2e-13, "invalid ready re-encoding")
    l.check(abs(actual-norm) < 1e-10, "decoded shape distance")
    l.check(np.array_equal(p[~mask], z[~mask]), "inactive rows")
    # Rasterization is per row and both width variants remain adjacent.
    images = base.copy()
    images[np.repeat(mask, 2)] = l.raster(z[mask], head.labels[mask])
    v = machine.infer(machine.scores(images))
    stats = {"max_inverse_error": diff, "shape_norm": actual,
             "actual_ready_norm": float(np.linalg.norm(c-head.w/2)),
             "field_id": v.field_sha, "clipped_in_inverse": report["clipped"]}
    return v, stats


def generate(root):
    l.check(l.e.identity() == l.load("optical_balance/LOCK.json"), "upstream lock")
    ref = l.load("optical_lineage/RESULTS.json")
    l.check(l.digest((l.HERE/"lineage.py").read_bytes()) == ref["source_sha256"]["lineage.py"], "code")
    chain, _ = l.authored(root)
    machine = l.Engine(root, chain[0].labels)
    points = [l.recover(h)[0] for h in chain]
    tables = [l.raster(p, h.labels) for p, h in zip(points, chain)]
    panels = {}
    for i, j in l.EDGES:
        p, q, head = points[i], points[j], chain[i]
        active = np.any(chain[i].w != chain[j].w, axis=1)
        shape = centered(q-p)
        norm = float(np.linalg.norm(shape))
        v, stats = infer(machine, head, p, q, active, tables[i], norm)
        l.check(v.field_sha == ref["recovered"][j]["balanced_field"], "actual field")
        rows = {"observed": (v, stats)}
        directions = {"reverse": -shape}
        for seed in l.SEEDS:
            for within, name in ((True, "same"), (False, "cross")):
                idx = l.permutation(head.labels, active, seed, within)
                directions[name+"_"+str(seed)] = shape[idx]
        for key, direction in directions.items():
            xy, stats = match(p, direction, norm)
            v, check = infer(machine, head, p, xy, active, tables[i], norm)
            rows[key] = (v, {**stats, **check})
        panels[f"{i}{j}"] = rows
        print("Recovered bounded controls", i, j, flush=True)
    return panels


def run(data, dest):
    panels = generate(data)
    opt = l.T.labels((data/"optdigits.tes").read_bytes(), 1797)
    sem = l.e.truth((data/"semeion.data").read_bytes())
    ref = l.load("optical_lineage/RESULTS.json")
    out = {"posthoc": True, "scenario_order": list(l.SCENARIOS), "edges": {},
           "source": {name: l.digest((l.HERE/name).read_bytes()) for name in
                      ("lineage.py", "RESULTS.json", "bounded.py")}}
    for edge, rows in panels.items():
        results = {}
        for key, (bundle, stats) in rows.items():
            totals, by_class, changed = [], [], []
            for k, name in enumerate(l.SCENARIOS):
                y, sl = (opt, slice(0, len(opt))) if k < 2 else (sem, slice(len(opt), None))
                z = bundle.votes[k % 2]["total"][sl]
                seen = rows["observed"][0].votes[k % 2]["total"][sl]
                if key == "observed":
                    record = ref["panels"][name]["generations"][int(edge[1])]["total"]
                    l.check(l.stats(y, z) == record, "original decision mismatch")
                totals.append(int((y == z).sum()))
                by_class.append(l.counts(y[y == z]).tolist())
                changed.append(int((z != seen).sum()))
            results[key] = {**stats, "correct": totals, "by_class": by_class, "different": changed}
        out["edges"][edge] = results
    raw = (json.dumps(l.rounded(out), sort_keys=True, indent=1, allow_nan=False)+"\n").encode()
    if dest:
        with dest.open("xb") as f:
            f.write(raw)
    else:
        l.check((l.HERE/"BOUNDED.json").read_bytes() == raw, "changed bounded replay")
    print("Verified legal ready inversion, matched shape movement and both optical panels.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    run(args.data, args.save)
