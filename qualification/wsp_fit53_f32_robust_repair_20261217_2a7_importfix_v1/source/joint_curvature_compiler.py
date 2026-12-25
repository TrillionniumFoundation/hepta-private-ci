#!/usr/bin/env python3
"""F32-target robust convex Q147/Belief49 inner approximation with exact checking.

Order: comparison rows in frozen witness order / ascending unsafe action,
then each group's +trust and -trust row, then the total head-radius row.
The common W1 charge-column deletion is fixed and outside this head norm.
"""
import gzip
import hashlib
import json
from fractions import Fraction as F
from io import BytesIO
from pathlib import Path
import numpy as np
from rigorous_tanh import (
    tangent_interval, encode_interval, decode_interval,
    lower_terminal_difference, CURVATURE_REMAINDER,
)

BETA = (0, 0, 0, 0, -1, 1)
MARGIN = F(1, 1 << 14)
RHO = F(1)
HEAD_RADIUS_SQUARED = F(16)
NUMERICAL_GUARD = F(1, 1 << 36)

def frac(x):
    if isinstance(x, (float, np.floating)):
        return F.from_float(float(x))
    return F(x)

def dot(a, b):
    return sum((frac(x) * frac(y) for x, y in zip(a, b)), F(0))

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")

def write_json(path, x, compressed=False):
    p = Path(path)
    raw = canonical(x) + b"\n"
    if compressed:
        raw = gzip.compress(raw, mtime=0)
    with p.open("xb") as f:
        f.write(raw)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def read_json(path):
    b = Path(path).read_bytes()
    if str(path).endswith(".gz"):
        b = gzip.decompress(b)
    return json.loads(b)

def head(model):
    n = model["network"]
    x = np.c_[np.asarray(n["w2"], dtype=np.float64),
              np.asarray(n["b2"], dtype=np.float64)].ravel()
    if x.shape != (196,) or not np.isfinite(x).all():
        raise ValueError("expected finite 4x49 head")
    return x

def compile_problem(all_hidden, all_masks, choices, reference, parent,
                    expected_states=13452, expected_groups=8202):
    """No solver, Actor, PRNG or data selection.  Preserve all frozen witnesses."""
    all_hidden = np.asarray(all_hidden, dtype=np.float64)
    all_masks = np.asarray(all_masks, dtype=np.bool_)
    if all_hidden.shape != (expected_states, 49) or all_masks.shape != (expected_states, 6):
        raise ValueError("wrong frozen design dimensions")
    if not np.isfinite(all_hidden).all() or not np.all(all_hidden[:, -1] == 1):
        raise ValueError("bad hidden/bias")
    if len(choices) != expected_groups:
        raise ValueError("wrong frozen group count")
    reference, parent = np.asarray(reference), np.asarray(parent)
    if reference.shape != (196,) or parent.shape != (196,):
        raise ValueError("wrong parameter dimensions")
    seen = np.zeros(len(all_hidden), dtype=np.int64)
    H, centers, rows, row_C, row_k = [], [], [], [], []
    group_ids = set()
    for gi, item in enumerate(choices):
        members = list(map(int, item["members"]))
        if not members or len(set(members)) != len(members):
            raise ValueError("invalid members")
        if any(i < 0 or i >= len(all_hidden) for i in members):
            raise ValueError("member outside design")
        seen[members] += 1
        h = all_hidden[members[0]]
        mask = all_masks[members[0]]
        if not np.array_equal(all_hidden[members], np.broadcast_to(h, (len(members), 49))):
            raise ValueError("hidden group mismatch")
        if not np.array_equal(all_masks[members], np.broadcast_to(mask, (len(members), 6))):
            raise ValueError("mask group mismatch")
        gid = int(item["group"])
        if gid in group_ids:
            raise ValueError("duplicate group id")
        group_ids.add(gid)
        safe = sorted(set(map(int, item["safe"])))
        w = int(item["witness"])
        legal = list(map(int, np.flatnonzero(mask)))
        if w not in safe or not safe or any(a not in legal for a in safe):
            raise ValueError("invalid frozen safe witness")
        hf = list(map(frac, h))
        z0 = dot(hf, reference[147:])
        interval = tangent_interval(z0)
        if abs(z0) + RHO >= 700:
            raise ValueError("clip-free trust region not proved")
        qr = [dot(hf, reference[49*j:49*(j+1)]) for j in range(3)]
        center = {"group": gid, "members": members, "safe": safe, "witness": w,
                  "legal": legal, "interval": encode_interval(interval),
                  "reference_q": [str(v) for v in qr]}
        centers.append(center)
        H.append(h.copy())
        for u in legal:
            if u in safe:
                continue
            beta = BETA[w] - BETA[u]
            margin = MARGIN  # Every unsafe action, regardless of tie order, gets storage margin.
            qref = (qr[w-1] if w in (1, 2, 3) else F(0))
            qref -= (qr[u-1] if u in (1, 2, 3) else F(0))
            k = qref + lower_terminal_difference(beta, F(0), interval, RHO) - margin
            c = np.zeros(196, dtype=np.float64)
            if w in (1, 2, 3):
                c[49*(w-1):49*w] += h
            if u in (1, 2, 3):
                c[49*(u-1):49*u] -= h
            c[147:] = float(beta * interval["g_mid"]) * h
            row_C.append(c)
            row_k.append(float(k))
            rows.append({"group_index": gi, "group": gid, "witness": w,
                         "unsafe": u, "beta": beta, "margin": str(margin),
                         "k_exact": str(k)})
    if not np.all(seen == 1):
        raise ValueError("groups do not partition all design states")
    H = np.asarray(H, dtype=np.float64)
    C = np.asarray(row_C, dtype=np.float64)
    k = np.asarray(row_k, dtype=np.float64)
    groups = np.asarray([r["group_index"] for r in rows], dtype=np.int64)
    curvature = np.asarray([abs(r["beta"]) / 10 for r in rows], dtype=np.float64)
    return {
        "H": H, "C": C, "k": k, "groups": groups, "curvature": curvature,
        "reference": reference.copy(), "parent": parent.copy(),
        "centers": centers, "rows": rows,
        "constraint_order": {
            "comparison": [0, len(rows)],
            "trust": [len(rows), len(rows) + 2 * len(H)],
            "radius": len(rows) + 2 * len(H),
            "trust_order": "group order; rho-d then rho+d",
        }
    }

def save_problem(directory, p):
    directory = Path(directory)
    arr = {k: p[k] for k in ("H", "C", "k", "groups", "curvature",
                             "reference", "parent")}
    with (directory / "PROBLEM_NUMERIC.npz").open("xb") as f:
        np.savez_compressed(f, **arr)
    receipt = write_json(directory / "EXACT_COEFFICIENTS.json.gz", {
        "centers": p["centers"], "rows": p["rows"],
        "constraint_order": p["constraint_order"],
        "margin": str(MARGIN), "rho": str(RHO),
        "head_radius_squared": str(HEAD_RADIUS_SQUARED),
        "coefficient_semantics": "stored binary64 hidden/reference are exact rationals"
    }, True)
    return receipt

def load_problem(directory):
    directory = Path(directory)
    raw = (directory / "PROBLEM_NUMERIC.npz").read_bytes()
    with np.load(BytesIO(raw), allow_pickle=False) as n:
        p = {k: n[k].copy() for k in n.files}
    p.update(read_json(directory / "EXACT_COEFFICIENTS.json.gz"))
    return p

def numerical_functions(p):
    """Binary64 proposal functions.  They never serve as the certificate."""
    H, C, k = p["H"], p["C"], p["k"]
    gi, curv = p["groups"], p["curvature"]
    center_delta = p["reference"] - p["parent"]
    nr, ng = len(k), len(H)
    def fun(x):
        v = x + center_delta
        return float(np.dot(v, v) / 2)
    def jac(x):
        return x + center_delta
    def con(x):
        d = H @ x[147:]
        comparison = C @ x + k - curv * np.square(d[gi])
        comparison -= float(NUMERICAL_GUARD)
        trust = np.empty(2 * ng)
        trust[0::2] = float(RHO) - d
        trust[1::2] = float(RHO) + d
        r = float(HEAD_RADIUS_SQUARED) - np.dot(x + center_delta, x + center_delta)
        return np.r_[comparison, trust, r]
    def conjac(x):
        d = H @ x[147:]
        J = np.zeros((nr + 2 * ng + 1, 196), dtype=np.float64)
        J[:nr] = C
        J[:nr, 147:] -= (2 * curv * d[gi])[:, None] * H[gi]
        J[nr:nr+2*ng:2, 147:] = -H
        J[nr+1:nr+2*ng:2, 147:] = H
        J[-1] = -2 * (x + center_delta)
        return J
    return fun, jac, con, conjac

def exact_check(p, theta, multipliers=None, max_dual_support=512):
    """Check original, un-tightened rational constraints and a valid dual gap.

    The finite numerical guard is a solver aid only; the reported objective
    gap refers to the frozen original conservative problem.  Nonnegative
    selected multipliers are valid even if they approximate KKT poorly.
    """
    theta = np.asarray(theta, dtype=np.float64)
    if theta.shape != (196,) or not np.isfinite(theta).all():
        raise ValueError("nonfinite candidate")
    tf = list(map(frac, theta))
    rf = list(map(frac, p["reference"]))
    pf = list(map(frac, p["parent"]))
    delta = [a-b for a, b in zip(tf, rf)]
    pc = [a-b for a, b in zip(tf, pf)]
    obj = sum((v*v for v in pc), F(0)) / 2
    ref_obj = sum(((a-b)**2 for a, b in zip(rf, pf)), F(0)) / 2
    group_eval = []
    h_cache = {}
    for gi, center in enumerate(p["centers"]):
        hf = list(map(frac, p["H"][gi]))
        d = dot(hf, delta[147:])
        q = [dot(hf, tf[49*j:49*(j+1)]) for j in range(3)]
        group_eval.append((d, q, decode_interval(center["interval"])))
    slacks = []
    for row in p["rows"]:
        gi, w, u, beta = row["group_index"], row["witness"], row["unsafe"], row["beta"]
        d, q, interval = group_eval[gi]
        qdiff = (q[w-1] if w in (1, 2, 3) else F(0))
        qdiff -= (q[u-1] if u in (1, 2, 3) else F(0))
        # Evaluate the polynomial even on a rejected point; validity of its
        # interpretation is separately enforced by every exact trust row.
        e = interval["eps0"] + RHO*interval["eps1"] + CURVATURE_REMAINDER*d*d
        lower = beta*(interval["t_mid"] + interval["g_mid"]*d) - abs(beta)*e
        slacks.append(qdiff + lower - F(row["margin"]))
    nr = len(slacks)
    for d, _, _ in group_eval:
        slacks.extend((RHO-d, RHO+d))
    norm2 = 2 * obj
    slacks.append(HEAD_RADIUS_SQUARED - norm2)
    def exact_gradient(index):
        if index < nr:
            row = p["rows"][index]
            gi, w, u, beta = row["group_index"], row["witness"], row["unsafe"], row["beta"]
            if gi not in h_cache:
                h_cache[gi] = list(map(frac, p["H"][gi]))
            hf = h_cache[gi]
            d, _, interval = group_eval[gi]
            g = [F(0)] * 196
            if w in (1, 2, 3):
                for j in range(49):
                    g[49*(w-1)+j] += hf[j]
            if u in (1, 2, 3):
                for j in range(49):
                    g[49*(u-1)+j] -= hf[j]
            factor = beta*interval["g_mid"] - 2*abs(beta)*CURVATURE_REMAINDER*d
            for j in range(49):
                g[147+j] = factor*hf[j]
            return g
        if index < nr + 2*len(group_eval):
            gi, parity = divmod(index - nr, 2)
            if gi not in h_cache:
                h_cache[gi] = list(map(frac, p["H"][gi]))
            sign = F(-1) if parity == 0 else F(1)
            return [F(0)]*147 + [sign*h for h in h_cache[gi]]
        if index == len(slacks)-1:
            return [-2*v for v in pc]
        raise IndexError(index)
    result = {
        "all_comparison_constraints_exact": all(v >= 0 for v in slacks[:nr]),
        "all_trust_constraints_exact": all(v >= 0 for v in slacks[nr:-1]),
        "head_radius_exact": slacks[-1] >= 0,
        "reference_objective_not_exceeded_exact": obj <= ref_obj,
        "objective_exact": str(obj), "reference_objective_exact": str(ref_obj),
        "head_norm_squared_exact": str(norm2),
        "minimum_comparison_slack_exact": str(min(slacks[:nr], default=F(0))),
        "minimum_trust_slack_exact": str(min(slacks[nr:-1], default=F(0))),
        "radius_slack_exact": str(slacks[-1]),
        "negative_constraint_indices": [i for i, v in enumerate(slacks) if v < 0],
        "comparison_count": nr, "trust_count": 2*len(group_eval),
        "constraint_count": len(slacks),
        "claim": "exact rational polynomial coefficients; independent F64 Actor check still required",
    }
    result["primal_pass"] = (
        result["all_comparison_constraints_exact"] and
        result["all_trust_constraints_exact"] and result["head_radius_exact"]
    )
    selected = []
    if multipliers is not None:
        mu = np.asarray(multipliers, dtype=np.float64)
        if mu.shape != (len(slacks),) or not np.isfinite(mu).all():
            result["dual_status"] = "unavailable: multiplier shape/nonfinite"
        else:
            order = sorted((i for i, v in enumerate(mu) if v > 0),
                           key=lambda i: (-float(mu[i]), i))[:max_dual_support]
            selected = [(i, frac(mu[i])) for i in order]
            residual = pc.copy()
            complementarity = F(0)
            for i, lam in selected:
                gradient = exact_gradient(i)
                complementarity += lam * slacks[i]
                residual = [v-lam*g for v, g in zip(residual, gradient)]
            residual2 = sum((v*v for v in residual), F(0))
            gap = complementarity + residual2/2
            lower = obj - gap
            result.update({
                "dual_status": "exact nonnegative-multiplier strong-convex lower bound",
                "dual_support": [{"constraint": i, "lambda": str(v)} for i, v in selected],
                "dual_complementarity_exact": str(complementarity),
                "dual_residual_norm_squared_exact": str(residual2),
                "dual_lower_bound_exact": str(lower),
                "objective_gap_upper_exact": str(gap),
                "fixed_problem_gap_le_1e_minus_8": result["primal_pass"] and gap <= F(1, 100000000),
            })
    else:
        result["dual_status"] = "not requested"
    return result
