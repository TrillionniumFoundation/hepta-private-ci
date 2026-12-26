"""Exact single-group safe-action distance, using already exposed design inputs.

This does not edit a model, read a test world, or execute an Actor. It proves a
lower bound for the fixed-B, frozen-terminal, real-coefficient Q147 family.
"""
from pathlib import Path
from fractions import Fraction as F
import argparse
import datetime
import gzip
import hashlib
import json
import math
import os
import time

for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
             "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[name] = "1"
import numpy as np


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    raw = canonical(value)
    with Path(path).open("xb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    return {"bytes": len(raw), "sha256": sha(raw)}


def frac(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("nonfinite input")
    return F.from_float(value)


def witness_projection(h2, y, fixed, safe, legal, witness):
    """Exact projection in score space; h2 > 0 and y has Q action keys 1,2,3."""
    unsafe = sorted(set(legal) - set(safe))
    uq = [u for u in unsafe if u in y]
    uf = [u for u in unsafe if u in fixed]
    target = dict(y)
    if witness in fixed:
        t = fixed[witness]
        if any(fixed[u] > t for u in uf):
            return None
        for u in uq:
            target[u] = min(y[u], t)
        derivative = None
        lower = None
    else:
        # Convex minimizer of (t-y_w)^2 + sum(max(y_u-t,0)^2),
        # optionally restricted by fixed unsafe scores. Sorted pooling is exact.
        t = y[witness]
        active = []
        for level in sorted((y[u] for u in uq), reverse=True):
            if level <= t:
                break
            active.append(level)
            t = (y[witness] + sum(active, F(0))) / (1 + len(active))
        lower = max((fixed[u] for u in uf), default=None)
        if lower is not None:
            t = max(t, lower)
        target[witness] = t
        for u in uq:
            target[u] = min(y[u], t)
        derivative = t - y[witness] - sum((max(y[u]-t, F(0)) for u in uq), F(0))
        if lower is None or t > lower:
            assert derivative == 0, "unconstrained stationarity"
        else:
            assert t == lower and derivative >= 0, "lower-bound KKT"
    new_scores = dict(fixed)
    new_scores.update(target)
    assert all(new_scores[witness] >= new_scores[u] for u in unsafe)
    score_distance = sum(((target[a] - y[a]) ** 2 for a in y), F(0))
    return {"witness": witness, "norm_squared": score_distance / h2,
            "score_distance_squared": score_distance, "level": t,
            "targets": target, "derivative": derivative, "fixed_lower": lower}


def serial_projection(row):
    if row is None:
        return None
    return {k: ({str(a): str(v) for a, v in value.items()} if isinstance(value, dict)
                else (str(value) if isinstance(value, F) else value))
            for k, value in row.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--protocol", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    protocol_raw = args.protocol.read_bytes()
    protocol = json.loads(protocol_raw)
    assert sha(Path(__file__).read_bytes()) == protocol["source_sha256"]
    root = args.root.resolve(strict=True)
    out = args.output
    out.mkdir(exist_ok=False)
    cpu, wall = time.process_time(), time.monotonic()
    save(out / "STARTED.json", {"utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                                "protocol_sha256": sha(protocol_raw)})
    for name, pin in protocol["inputs"].items():
        raw = (root / name).read_bytes()
        assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], name
    parent = json.loads(gzip.decompress((root / protocol["parent"]).read_bytes()))
    candidate = json.loads(gzip.decompress((root / protocol["candidate"]).read_bytes()))
    for name in set(parent) | set(candidate):
        if name != "network":
            assert parent[name] == candidate[name]
    pnet, cnet = parent["network"], candidate["network"]
    theta0 = np.c_[np.asarray(pnet["w2"]), np.asarray(pnet["b2"])]
    theta1 = np.c_[np.asarray(cnet["w2"]), np.asarray(cnet["b2"])]
    assert theta0.shape == theta1.shape == (4, 49)
    with np.load(root / protocol["qp"]) as f:
        assert np.array_equal(f["center"], theta0[:3].reshape(-1))
        assert np.array_equal(f["theta"], theta1[:3].reshape(-1))
        assert np.array_equal(f["belief"], theta1[3])
    q0 = [tuple(map(frac, row)) for row in theta0[:3]]
    q1 = [tuple(map(frac, row)) for row in theta1[:3]]
    upper = sum(((a-b)**2 for row0, row1 in zip(q0, q1)
                 for a,b in zip(row0,row1)), F(0))
    with np.load(root / protocol["representations"]) as f:
        hidden, masks = f["hidden49"].copy(), f["masks"].copy()
    with np.load(root / protocol["forward"]) as f:
        scores = f["hybrid_q"].copy()
    groups = json.loads((root / protocol["groups"]).read_text())["groups"]
    meta = json.loads((root / protocol["metadata"]).read_text())
    assert hidden.shape == (13452,49) and masks.shape == scores.shape == (13452,6)
    assert len(groups) == 8202 and len(meta) == 13452
    assert np.isfinite(hidden).all() and np.isfinite(scores).all()
    assert (hidden[:,48] == 1).all()
    worst = None
    positive = 0
    witnesses = 0
    infeasible_witnesses = 0
    visited = set()
    actual_candidate_relaxation_failures = 0
    with (out / "PRIVATE_GROUP_DISTANCES.jsonl.gz").open("xb") as raw:
        with gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0) as stream:
            for group in groups:
                assert time.monotonic() - wall < protocol["wall_seconds"], "bounded proof deadline"
                indices = group["member_indices"]
                assert indices and len(set(indices)) == len(indices)
                assert not (set(indices) & visited)
                visited.update(indices)
                i = indices[0]
                safe = set(meta[i]["safe"])
                for j in indices:
                    assert np.array_equal(hidden[i],hidden[j]) and np.array_equal(masks[i],masks[j])
                    assert np.array_equal(scores[i,[0,4,5]],scores[j,[0,4,5]])
                    safe &= set(meta[j]["safe"])
                assert safe == set(group["safe_intersection"]) and safe
                legal = [a for a in range(6) if bool(masks[i,a])]
                assert safe <= set(legal)
                h = tuple(map(frac, hidden[i]))
                h2 = sum((x*x for x in h),F(0))
                assert h2 >= 1
                y = {a:sum((x*w for x,w in zip(h,q0[a-1])),F(0)) for a in (1,2,3)}
                fixed = {a:frac(scores[i,a]) for a in (0,4,5)}
                options = []
                for a in sorted(safe):
                    witnesses += 1
                    p = witness_projection(h2,y,fixed,safe,legal,a)
                    if p is None:
                        infeasible_witnesses += 1
                    else:
                        options.append(p)
                assert options, "no safe action even in single-group closure"
                best = min(options,key=lambda p:(p["norm_squared"],p["witness"]))
                bound = best["norm_squared"]
                positive += int(bound > 0)
                candidate_scores = dict(fixed)
                candidate_scores.update({a:sum((x*w for x,w in zip(h,q1[a-1])),F(0)) for a in (1,2,3)})
                unsafe = [a for a in legal if a not in safe]
                candidate_safe = (not unsafe or max(candidate_scores[a] for a in safe) >=
                                  max(candidate_scores[a] for a in unsafe))
                actual_candidate_relaxation_failures += int(not candidate_safe)
                assert candidate_safe and bound <= upper
                row = {"group":group["group"],"members":indices,"safe":sorted(safe),"legal":legal,
                       "norm_squared":str(bound),"best":serial_projection(best),
                       "options":[serial_projection(p) for p in options],"h_squared":str(h2)}
                stream.write(canonical(row))
                if worst is None or bound > F(worst["norm_squared"]):
                    worst = dict(row, hidden=[str(x) for x in h],
                                 q0_scores={str(a):str(x) for a,x in y.items()},
                                 fixed_scores={str(a):str(x) for a,x in fixed.items()})
        raw.flush()
        os.fsync(raw.fileno())
    assert visited == set(range(13452))
    lower = F(worst["norm_squared"])
    support_pin = save(out / "PRIVATE_MAXIMUM_SUPPORT.json",worst)
    group_raw = (out / "PRIVATE_GROUP_DISTANCES.jsonl.gz").read_bytes()
    summary = {"schema":"fixed-belief-all-safe-single-group-distance-bound-v1",
               "protocol_sha256":sha(protocol_raw),"source_sha256":protocol["source_sha256"],
               "groups":len(groups),"states":len(visited),"witnesses_checked":witnesses,
               "fixed_witness_infeasible":infeasible_witnesses,"positive_distance_groups":positive,
               "candidate_closure_failures":actual_candidate_relaxation_failures,
               "global_q_distance_squared_lower_bound_exact":str(lower),
               "candidate_q_distance_squared_upper_bound_exact":str(upper),
               "lower_q_distance_display":math.sqrt(float(lower)),
               "candidate_q_distance_display":math.sqrt(float(upper)),
               "squared_distance_relative_lower_bound":float(lower/upper),
               "worst_group":worst["group"],"worst_group_safe":worst["safe"],
               "worst_group_witness":worst["best"]["witness"],
               "private_support":support_pin,
               "private_group_stream":{"bytes":len(group_raw),"sha256":sha(group_raw)},
               "cpu_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-wall,
               "fresh_entropy_draws":0,"new_worlds":0,"actor_calls":0,"weights_changed":False,
               "scope":protocol["scope"],"model_quality_claim":False}
    save(out / "SUMMARY.json",summary)
    print(json.dumps(summary,sort_keys=True))


if __name__ == "__main__":
    main()
