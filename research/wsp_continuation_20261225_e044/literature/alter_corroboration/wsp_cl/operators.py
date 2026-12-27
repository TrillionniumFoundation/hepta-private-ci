"""Closed-form edit operators on LoRA updates (no gradients, no torch).

Every operator maps a base update (factors as ``wsp_cl.lora.load_adapter`` returns them, or plain ``{key: (A, B)}``)
to an edited update of the same form and returns ``(factors, details)``: factors[key] = (A' [r', in], B' [out, r'])
with Delta-W' = B' @ A' (scale 1, float64, natural key order); details holds per-module numbers.

Notation (paper, Sec. III): per module, C_n = E_new[x x^T], C_g = E_guard[x x^T], M_s = C_n + s C_g + mu I.

  ridge_map(base, cov_new, cov_guard, s, ...)    A' = A C_n M_s^-1 (Proposition 1: the unique minimizer of
                                                 J_s over all dense Delta-W' is B A', so B and the rank are kept)
  recipe_fs(base, stats, s)                      the weight program of the paper (ALTER-R, "F_s"): ridge_map with
                                                 C_g = 1/4 C_a + 3/4 C_anchor, mu = 1e-3 tr(C_g)/d, and the two
                                                 flow-time MLP modules projected onto the guard null space (O4)
  nullspace(base, cov_guard, energy)             O4: A' = A (I - U_k U_k^T), U_k = top eigenvectors of C_g holding
                                                 `energy` of its trace
  alphaedit(base, cov_new, cov_guard, ...)       AlphaEdit's projected refit (first edit, K_p = 0):
                                                 A'^T = (P C_n + beta I)^-1 P C_n A^T, P = I - U_k U_k^T
  regmean(base, cov_new, cov_guard, alpha)       RegMean of (W0 + dW_S, n_new C_n) with (W0, n_g C_g):
                                                 A' = A G1~ (G0~ + G1~)^-1, off-diagonals scaled by alpha
  svd_truncate(base, k), dg_hard(base)           keep the top-k / Gavish-Donoho singular components per module
  retain(base, alpha), per_module_scale(...)     RETAIN-style interpolation Delta-W' = alpha Delta-W (lora_B x alpha)

With alpha = 1 and mu = 0, RegMean equals ridge_map with s = n_g / n_new (examples/minimal_ridge.py checks this).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from wsp_cl import lora
from wsp_cl.guard_mix import recipe_guard
from wsp_cl.lora import RANK_RTOL, Pair, frob_norm, from_svd, lora_svd
from wsp_cl.moments import Moments, StatsRoot, as_moments

# pi0.5's flow-time MLP (inputs: sinusoidal embeddings of a scalar): low-rank statistics, see paper Sec. III-C
TIME_MLP = ("model.time_mlp_in", "model.time_mlp_out")

Factors2 = dict[str, Pair]
Result = tuple[Factors2, dict[str, Any]]
FactorsLike = str | Path | Mapping[str, tuple]


def _pairs(x: FactorsLike) -> Factors2:
    return lora.pairs(lora.load_adapter(x)[1] if isinstance(x, (str, Path)) else x)


def _cov(m: Moments, key: str, dim: int, name: str) -> np.ndarray:
    C = m[key]
    if C.shape != (dim, dim):
        raise ValueError(f"{name}[{key}] is {C.shape}, the module has {dim} inputs")
    return C


def _empty(m: int, n: int) -> Pair:
    return np.zeros((0, n)), np.zeros((m, 0))


def _removed(new: Pair, old: Pair) -> float:
    e0 = frob_norm(*old) ** 2
    return 1.0 - frob_norm(*new) ** 2 / e0 if e0 > 0 else 0.0


def top_energy(C: np.ndarray, energy: float) -> np.ndarray:
    """U_k: the leading eigenvectors of C (descending) whose eigenvalues sum to >= energy * tr(C), smallest such k.
    The same floating-point steps as the submitted programs' time-MLP branch."""
    C = (C + C.T) / 2
    w, U = np.linalg.eigh(C)
    w, U = np.clip(w[::-1], 0.0, None), np.ascontiguousarray(U[:, ::-1])
    total = float(w.sum())
    k = 0 if total <= 0 else min(int(np.searchsorted(np.cumsum(w), energy * total * (1 - 1e-12))) + 1, w.size)
    return U[:, :k]


def top_threshold(C: np.ndarray, threshold: float) -> np.ndarray:
    """U_k: every eigenvector of C with eigenvalue > threshold (AlphaEdit's published choice, threshold 1e-2)."""
    C = (C + C.T) / 2
    w, U = np.linalg.eigh(C)
    w, U = w[::-1], np.ascontiguousarray(U[:, ::-1])
    return U[:, : int(np.sum(w > threshold))]


# ----------------------------------------------------------------------------------------------- ridge map


def ridge_map(base: FactorsLike, cov_new: Any, cov_guard: Any, s: float, *, mu: float | Mapping[str, float] | None = None,
              mu_rel: float = 1e-3, mu_ref: str = "guard", anchor: str = "zero", skip: Sequence[str] = ()) -> Result:
    """Input-side ridge map, B unchanged; per module (d = its input size):

        anchor "zero":  A' = A C_n (C_n + s C_g + mu I)^-1
                        minimizes E_new ||(A' - A) x||^2 + s E_guard ||A' x||^2 + mu ||A'||_F^2 (Proposition 1);
        anchor "base":  A' = A (C_n + mu I) (C_n + s C_g + mu I)^-1   (mu ||A' - A||_F^2 instead).

    mu: an absolute value (or {key: value}); otherwise mu = mu_rel * tr(C_ref) / d with C_ref = C_g ("guard", the
    recipe's choice), C_n ("new") or C_n + s C_g ("system"). Modules in skip are returned unchanged."""
    if anchor not in ("zero", "base"):
        raise ValueError(f"anchor must be 'zero' or 'base', not {anchor!r}")
    if mu_ref not in ("guard", "new", "system"):
        raise ValueError(f"mu_ref must be 'guard', 'new' or 'system', not {mu_ref!r}")
    P = _pairs(base)
    N = as_moments(cov_new, [k for k in P if k not in skip], "cov_new")
    G = as_moments(cov_guard, [k for k in P if k not in skip], "cov_guard")
    out, details = {}, {}
    for k, (A, B) in P.items():
        if k in skip:
            out[k] = (A, B)
            continue
        d = A.shape[1]
        Cn, Cg = _cov(N, k, d, "cov_new"), _cov(G, k, d, "cov_guard")
        if mu is not None:
            mu_k = float(mu[k] if isinstance(mu, Mapping) else mu)
        else:
            ref = {"guard": np.trace(Cg), "new": np.trace(Cn), "system": np.trace(Cn) + s * np.trace(Cg)}[mu_ref]
            mu_k = mu_rel * float(ref) / d
        M = Cn + s * Cg
        M[np.diag_indices(d)] += mu_k
        rhs = Cn @ A.T if anchor == "zero" else Cn @ A.T + mu_k * A.T
        A2 = np.linalg.solve(M, rhs).T
        out[k] = (A2, B)
        details[k] = {"s": float(s), "mu": mu_k, "removed": _removed((A2, B), (A, B))}
    return out, {"s": float(s), "mu_rel": mu_rel, "mu_ref": mu_ref, "anchor": anchor, "details": details}


def recipe_fs(base: FactorsLike, stats: str | Path | StatsRoot, s: float, *, w_a: float = 0.25, mu_rel: float = 1e-3,
              mu_ref: str = "guard", time_mlp: str = "o4", energy: float = 0.9, time_keys: Sequence[str] = TIME_MLP) -> Result:
    """The paper's weight program ALTER-R (recipe F_s), as submitted by the first agent session
    (programs/session_s3/program.py, which fixes s = 3; the paper sweeps s in {0.3, 1, 3, 10}). Same floating-point operations as that program, so
    with the same numpy / LAPACK build and thread count the factors are bit-identical.

    stats: a directory with roles newtask/, guard_practice/ (all guarded inputs) and guard_practice_a/ (tier a only).
    Per module: C_g = w_a C_a + (1 - w_a) C_anchor (wsp_cl.guard_mix), mu = mu_rel tr(C_g) / d (mu_ref "guard") or
    mu_rel tr(C_n + s C_g) / d (mu_ref "system"; the ablation's small ridge uses mu_rel = 1e-6 with it),
    A' = solve(C_n + s C_g + mu I, (A C_n)^T, assume_a="pos")^T, stored as float32; B unchanged.
    The flow-time MLP modules (time_keys): time_mlp "o4" = guard null-space projection at `energy` (the s = 3 session's choice),
    "zero" = no update (the s = 0.5 session's choice), "keep" = unchanged, "ridge" = the same ridge map (diverges at inference with
    small mu, paper Sec. III-C and the ablation)."""
    import scipy.linalg as la

    if time_mlp not in ("o4", "zero", "keep", "ridge"):
        raise ValueError(f"time_mlp must be 'o4', 'zero', 'keep' or 'ridge', not {time_mlp!r}")
    if mu_ref not in ("guard", "system"):
        raise ValueError(f"mu_ref must be 'guard' or 'system' for the recipe, not {mu_ref!r}")
    st = stats if isinstance(stats, StatsRoot) else StatsRoot(stats)
    P = _pairs(base)
    out, details = {}, {}
    for key in sorted(P):  # the prelude's MODULES order (lexicographic); the result does not depend on it
        A, B = P[key]
        guard = st.acts("guard_practice", key)
        C = guard["second"]
        if key in time_keys and time_mlp != "ridge":
            if time_mlp == "o4":
                Uk = top_energy(C, energy)
                mapped = A - (A @ Uk) @ Uk.T
            elif time_mlp == "zero":  # as programs/session_s0.5: A kept, B zeroed (the stored tensors keep their shapes)
                out[key] = (A, B * 0.0)
                details[key] = {"time_mlp": "zero"}
                continue
            else:
                mapped = A
            details[key] = {"time_mlp": time_mlp}
        else:
            tier_a = st.acts("guard_practice_a", key)
            Cg = recipe_guard(guard["n"], C, tier_a["n"], tier_a["second"], w_a)
            Cn = st.acts("newtask", key)["second"]
            if mu_ref == "guard":
                ridge = mu_rel * np.trace(Cg) / Cg.shape[0]
            else:
                ridge = mu_rel * np.trace(Cn + s * Cg) / Cg.shape[0]
            system = Cn + s * Cg + ridge * np.eye(Cg.shape[0])
            mapped = la.solve(system, (A @ Cn).T, assume_a="pos").T
            details[key] = {"mu": float(ridge)}
        out[key] = (mapped.astype(np.float32).astype(np.float64), B)
    return {k: out[k] for k in lora.sort_keys(out)}, {"s": float(s), "w_a": w_a, "mu_rel": mu_rel, "mu_ref": mu_ref,
                                                         "time_mlp": time_mlp, "energy": energy, "details": details}


# ----------------------------------------------------------------------------------------------- null space family


def nullspace(base: FactorsLike, cov_guard: Any, energy: float = 0.9) -> Result:
    """O4: A' = A (I - U_k U_k^T) with U_k = top_energy(C_g, energy); Delta-W' x = 0 on span(U_k)."""
    if not 0 < energy <= 1:
        raise ValueError(f"energy = {energy} is a fraction in (0, 1]")
    P = _pairs(base)
    G = as_moments(cov_guard, list(P), "cov_guard")
    out, details = {}, {}
    for k, (A, B) in P.items():
        Uk = top_energy(_cov(G, k, A.shape[1], "cov_guard"), energy)
        A2 = A - (A @ Uk) @ Uk.T
        out[k] = (A2, B)
        details[k] = {"k": int(Uk.shape[1]), "dim": int(A.shape[1]), "removed": _removed((A2, B), (A, B))}
    return out, {"energy": float(energy), "details": details}


def alphaedit(base: FactorsLike, cov_new: Any, cov_guard: Any, *, energy: float = 0.9, beta_rel: float = 1e-3,
              threshold: float | None = None, l2: float | None = None, n_new: int | Mapping[str, int] | None = None,
              time_o4: bool = False, time_keys: Sequence[str] = TIME_MLP) -> Result:
    """AlphaEdit (Fang et al., ICLR 2025, eq. 14, in the solve form of the official code), first edit:
        A'^T = (P C_n + beta I)^-1 P C_n A^T,   P = I - U_k U_k^T,   B unchanged.
    U_k: top_energy(C_g, energy), or every direction with eigenvalue > threshold when threshold is given.
    beta = beta_rel tr(C_g) / d, or l2 / n_new when l2 is given (official code: L2 I next to K1 K1^T = n_new C_n).
    The paper's ALTER-N is the published configuration threshold=1e-2, l2=10 (n_new = new-task sample count).
    time_o4: the flow-time MLP modules get the projection only (A' = A P), no refit."""
    P_ = _pairs(base)
    N = as_moments(cov_new, list(P_), "cov_new")
    G = as_moments(cov_guard, list(P_), "cov_guard")
    out, details = {}, {}
    for key, (A, B) in P_.items():
        d = A.shape[1]
        C0 = _cov(G, key, d, "cov_guard")
        Uk = top_energy(C0, energy) if threshold is None else top_threshold(C0, threshold)
        if time_o4 and key in time_keys:
            mapped = A - (A @ Uk) @ Uk.T
        else:
            Cn = _cov(N, key, d, "cov_new")
            PCn = Cn - Uk @ (Uk.T @ Cn)
            if l2 is None:
                beta = beta_rel * float(np.trace(C0)) / d
            else:
                nn = n_new if n_new is not None else N.n(key)
                beta = float(l2) / float(nn[key] if isinstance(nn, Mapping) else nn)
            system = PCn.copy()
            system[np.diag_indices(d)] += beta
            mapped = np.linalg.solve(system, PCn @ A.T).T
        out[key] = (mapped, B)
        details[key] = {"k": int(Uk.shape[1]), "removed": _removed((mapped, B), (A, B))}
    return out, {"energy": energy, "beta_rel": beta_rel, "threshold": threshold, "l2": l2, "time_o4": time_o4,
                 "details": details}


def _offdiag(G: np.ndarray, alpha: float) -> np.ndarray:
    """RegMean Sec. 3.3: G~ = alpha G + (1 - alpha) diag(G)."""
    return alpha * G + (1.0 - alpha) * np.diag(np.diag(G))


def regmean(base: FactorsLike, cov_new: Any, cov_guard: Any, alpha: float = 0.9, *,
            n_new: int | Mapping[str, int] | None = None, n_guard: int | Mapping[str, int] | None = None,
            time_o4: bool = False, time_keys: Sequence[str] = TIME_MLP) -> Result:
    """RegMean (Jin et al., ICLR 2023): merge W0 (Gram G0 = n_g C_g) with W0 + dW_S (G1 = n_new C_n) layer by layer:
        dW_M = dW_S G1~ (G0~ + G1~)^-1  =>  A' = A G1~ (G0~ + G1~)^-1, B unchanged.
    Counts default to the statistics' own n. time_o4: the flow-time MLP modules get O4 at energy 0.9 instead."""
    P = _pairs(base)
    N = as_moments(cov_new, list(P), "cov_new")
    G = as_moments(cov_guard, list(P), "cov_guard")

    def count(x, m, key):
        x = m.n(key) if x is None else x
        return float(x[key] if isinstance(x, Mapping) else x)

    out = {}
    for key, (A, B) in P.items():
        d = A.shape[1]
        Cg = _cov(G, key, d, "cov_guard")
        if time_o4 and key in time_keys:
            Uk = top_energy(Cg, 0.9)
            out[key] = (A - (A @ Uk) @ Uk.T, B)
            continue
        G0 = _offdiag(count(n_guard, G, key) * Cg, alpha)
        G1 = _offdiag(count(n_new, N, key) * _cov(N, key, d, "cov_new"), alpha)
        out[key] = (np.linalg.solve(G0 + G1, G1 @ A.T).T, B)
    return out, {"alpha": float(alpha), "time_o4": time_o4}


# ----------------------------------------------------------------------------------------------- spectral, scaling


def svd_truncate(base: FactorsLike, k: int) -> Result:
    """Keep each module's top-k singular components (all nonzero ones if fewer)."""
    if k < 0:
        raise ValueError(f"k = {k} < 0")
    out, details = {}, {}
    for key, (A, B) in _pairs(base).items():
        U, s, Vt = lora_svd(A, B)
        kk = min(int(k), lora.numerical_rank(s))
        out[key] = from_svd(U[:, :kk], s[:kk], Vt[:kk])
        details[key] = {"kept": kk, "energy_kept": float(np.sum(s[:kk] ** 2) / np.sum(s**2)) if s.any() else 0.0}
    return out, {"k": int(k), "details": details}


def dg_omega(beta: float) -> float:
    """Gavish & Donoho (2014), unknown noise: tau = omega(beta) * median singular value."""
    return 0.56 * beta**3 - 0.95 * beta**2 + 1.82 * beta + 1.43


def dg_hard(base: FactorsLike) -> Result:
    """Per module keep the singular components of Delta-W above tau = omega(beta) * median(sigma), beta = the aspect
    ratio of the full matrix and the median over the nonzero singular values of the LoRA delta."""
    out, details = {}, {}
    for k, (A, B) in _pairs(base).items():
        U, s, Vt = lora_svd(A, B)
        m, n = B.shape[0], A.shape[1]
        beta = min(m, n) / max(m, n)
        nz = s > RANK_RTOL * s.max(initial=0.0)
        if not nz.any():
            out[k], details[k] = _empty(m, n), {"kept": 0}
            continue
        tau = dg_omega(beta) * float(np.median(s[nz]))
        keep = s > tau
        out[k] = from_svd(U[:, keep], s[keep], Vt[keep])
        details[k] = {"tau": tau, "kept": int(keep.sum())}
    return out, {"details": details}


def retain(base: FactorsLike, alpha: float) -> Result:
    """Delta-W' = alpha Delta-W on every module (lora_B x alpha): W(alpha) = (1 - alpha) W0 + alpha (W0 + dW_S)."""
    return {k: (A, B * alpha) for k, (A, B) in _pairs(base).items()}, {"alpha": float(alpha)}


def per_module_scale(base: FactorsLike, alphas: Mapping[str, float], default: float = 1.0) -> Result:
    """Delta-W'_m = alphas[m] Delta-W_m (default for modules not in alphas)."""
    P = _pairs(base)
    unknown = sorted(set(alphas) - set(P))
    if unknown:
        raise KeyError(f"alphas for unknown modules, e.g. {unknown[:3]}")
    return {k: (A, B * float(alphas.get(k, default))) for k, (A, B) in P.items()}, {"default": float(default)}


def energy_terms(edit: Mapping[str, Pair], base: Mapping[str, Pair], cov_new: Any, cov_guard: Any,
                 keys: Sequence[str] | None = None) -> dict[str, float]:
    """Output-space terms of Proposition 2, summed over modules (no dense matrices):
    T_n = sum E_new ||(dW' - dW_S) x||^2, T_g = sum E_guard ||dW' x||^2, N = sum ||dW'||_F^2, and P_n / P_g of S."""
    N, G = as_moments(cov_new), as_moments(cov_guard)
    tot = dict.fromkeys(("T_n", "T_g", "N", "P_n", "P_g"), 0.0)
    for k in keys or lora.sort_keys(edit):
        (A2, B2), (A, B) = lora.pair(edit[k]), lora.pair(base[k])
        Cn, Cg = N[k], G[k]
        Ad, Bd = np.vstack([A2, A]), np.hstack([B2, -B])
        tot["T_n"] += float(np.sum((Bd.T @ Bd) * (Ad @ Cn @ Ad.T)))
        tot["T_g"] += float(np.sum((B2.T @ B2) * (A2 @ Cg @ A2.T)))
        tot["N"] += frob_norm(A2, B2) ** 2
        tot["P_n"] += float(np.sum((B.T @ B) * (A @ Cn @ A.T)))
        tot["P_g"] += float(np.sum((B.T @ B) * (A @ Cg @ A.T)))
    return tot


__all__ = ["TIME_MLP", "ridge_map", "recipe_fs", "nullspace", "alphaedit", "regmean", "svd_truncate", "dg_hard",
           "dg_omega", "retain", "per_module_scale", "top_energy", "top_threshold", "energy_terms"]
