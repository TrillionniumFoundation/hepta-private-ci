"""Frontier gain: an arm's retention change minus the retention the reference frontier reaches at the arm's learning.

Points are arms in the (L, R) plane, both in percentage points relative to the base policy on the same paired
episodes (L: change on the new task; R: equal-weight mean change on retention tiers a, b1, b2, c). The frontier of a
point set is the upper boundary of its convex hull, made non-increasing from the right:

    mono(q) = max{hull(l) : q <= l <= Lmax},   mono(q) = hull(Lmax) for q > Lmax
    frontier gain of an arm = R(arm) - mono(L(arm))

In a bootstrap the frontier is rebuilt in every replicate from the same resample as the arm (wsp_eval.stats.
joint_bootstrap gives replicates that are joint over all arms), so the interval covers the frontier's own noise.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from wsp_eval import stats as st

TOL_NODE = 1e-9
# The 18 reference points of the paper's frontier for the first new task (arm names as in the released records):
# the base policy, the gradient LoRA S, RETAIN scalings, rank truncation, magnitude / top-k masks, a gated adapter,
# guard null-space projections and plain ridge maps.
PAPER_FRONTIER = ("v044", "S", "retain_a0.5", "retain_a0.75", "retain_a0.875", "O1_retain_a0.9375", "O2_svd_k2",
                  "O3_mt_p25", "O4_ns_e0.9", "O5_top2", "gate_U32", "ns_e0.9_x1.5", "ns_e0.9_x2", "ns_e0.5", "ns_e0.7",
                  "R0.1", "R1", "R10")


def hull_at(Ls: np.ndarray, Rs: np.ndarray, q: np.ndarray) -> np.ndarray:
    """mono(q) for B point sets at once. Ls, Rs: (B, m) points; q: (B,). The largest value at q of any segment
    between two points that straddle q (Li < q < Lj), or the largest R among points with L >= q, whichever is
    higher; for q > Lmax the largest R at Lmax."""
    qq = q[:, None, None]
    Li, Lj = Ls[:, :, None], Ls[:, None, :]
    Ri, Rj = Rs[:, :, None], Rs[:, None, :]
    valid = (Li < qq) & (qq < Lj)
    with np.errstate(divide="ignore", invalid="ignore"):
        interp = Ri + (qq - Li) / (Lj - Li) * (Rj - Ri)
    best_pair = np.where(valid, interp, -np.inf).max(axis=(1, 2))
    Lmax = Ls.max(1)
    right = np.where(Ls == Lmax[:, None], Rs, -np.inf).max(1)
    pts = np.where(Ls >= q[:, None], Rs, -np.inf).max(1)
    return np.where(q > Lmax, right, np.maximum(best_pair, pts))


def vertices(Ls: Sequence[float], Rs: Sequence[float], names: Sequence[str]) -> list[tuple[float, float, str]]:
    """Vertices of the upper hull of the point estimates, by increasing L. Coincident points are merged (names joined
    by "/"); of points with the same L only the highest is kept; a point on or below a segment that straddles it is
    not a vertex."""
    groups: list[list] = []
    for l, r, n in zip(Ls, Rs, names):
        for g in groups:
            if abs(g[0] - l) <= 1e-12 and abs(g[1] - r) <= 1e-12:
                g[2].append(n)
                break
        else:
            groups.append([float(l), float(r), [n]])
    best: dict[float, list] = {}
    for g in groups:
        if g[0] not in best or g[1] > best[g[0]][1]:
            best[g[0]] = g
    cand = sorted(best.values(), key=lambda g: g[0])
    out = []
    for g in cand:
        if g is not cand[0] and g is not cand[-1]:
            covered = any(a[0] < g[0] < b[0] and a[1] + (g[0] - a[0]) / (b[0] - a[0]) * (b[1] - a[1]) >= g[1] - TOL_NODE
                          for a in cand for b in cand)
            if covered:
                continue
        out.append((g[0], g[1], "/".join(sorted(g[2]))))
    return out


def active(verts: Sequence[tuple[float, float, str]], q: float) -> list[str]:
    """The vertices that determine mono(q)."""
    top = max(range(len(verts)), key=lambda k: (verts[k][1], -k))
    if q <= verts[top][0] + TOL_NODE:
        return [verts[top][2]]
    if q > verts[-1][0] + TOL_NODE:
        return [verts[-1][2]]
    on = [v[2] for v in verts if abs(v[0] - q) <= TOL_NODE]
    if on:
        return on[:1]
    left = max((v for v in verts if v[0] < q), key=lambda v: v[0])
    right = min((v for v in verts if v[0] > q), key=lambda v: v[0])
    return [left[2], right[2]]


def frontier_gain(boot: st.JointBoot, arm: str, frontier_arms: Sequence[str], *,
                  retention: Sequence[str] = st.R_ABC, levels: Sequence[float] = st.LEVELS) -> dict:
    """Frontier gain of `arm` against the frontier of `frontier_arms` (all in the table of `boot`), in pp.
    Returns {"gain": Estimate, "frontier_at_L": float, "active": [...], "frac_L_above_Lmax": float}."""
    L, R = {}, {}
    for a in dict.fromkeys([*frontier_arms, arm]):
        (lp, lr), (rp, rr) = boot.learning(a), boot.retention(a, retention)
        L[a], R[a] = (100.0 * lp, 100.0 * lr), (100.0 * rp, 100.0 * rr)
    ids = list(frontier_arms)
    Lp, Rp = np.array([[L[i][0] for i in ids]]), np.array([[R[i][0] for i in ids]])
    Lr, Rr = np.column_stack([L[i][1] for i in ids]), np.column_stack([R[i][1] for i in ids])
    ref_p = float(hull_at(Lp, Rp, np.array([L[arm][0]]))[0])
    ref_r = hull_at(Lr, Rr, L[arm][1])
    return {"gain": st.summarize(R[arm][0] - ref_p, R[arm][1] - ref_r, levels), "frontier_at_L": ref_p,
            "active": active(vertices(Lp[0], Rp[0], ids), float(L[arm][0])),
            "frac_L_above_Lmax": float(np.mean(L[arm][1] > Lr.max(axis=1)))}
