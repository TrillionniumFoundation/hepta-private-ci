"""The whole strength path s -> A'(s) of the ridge map from one generalized eigendecomposition.

Per module: C_n + mu I = L L^T,  L^-1 C_g L^-T = V Lambda V^T,  H = V^T L^-1,  G = A C_n H^T, so

    A'(s) = A C_n (C_n + s C_g + mu I)^-1 = G diag(1 / (1 + s lambda)) H        (paper, Sec. III-C)

i.e. along each generalized eigendirection the update is multiplied by 1/(1 + s lambda_i), lambda_i being the ratio
of guarded-input energy to new-task energy in that direction (a soft null space computed once for all s).
mu is held fixed along the path (for the recipe: mu = 1e-3 tr(C_g) / d, which does not depend on s).

Along the path (Proposition 2) T_g(s) = E_guard ||B A'(s) x||^2 is non-increasing and
T_n(s) = E_new ||B (A'(s) - A) x||^2 + mu ||B A'(s)||_F^2 is non-decreasing; the first-order condition gives
dT_n / dT_g = -s exactly when the mu term is included in T_n.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np


class ModulePath:
    """The ridge path of one module: A(s), and the output-space terms for a given B."""

    def __init__(self, A: np.ndarray, Cn: np.ndarray, Cg: np.ndarray, mu: float):
        import scipy.linalg as la

        A, Cn, Cg = (np.asarray(x, np.float64) for x in (A, Cn, Cg))
        d = Cn.shape[0]
        self.A, self.Cn, self.Cg, self.mu = A, Cn, Cg, float(mu)
        L = la.cholesky(Cn + mu * np.eye(d), lower=True)
        K = la.solve_triangular(L, la.solve_triangular(L, Cg, lower=True).T, lower=True)
        lam, V = np.linalg.eigh((K + K.T) / 2)
        self.lam = np.clip(lam, 0.0, None)
        self.H = V.T @ la.solve_triangular(L, np.eye(d), lower=True)  # V^T L^-1
        self.G = A @ Cn @ self.H.T
        self._N = self.H @ Cn @ self.H.T

    def A_of(self, s: float) -> np.ndarray:
        """A'(s) = G diag(1/(1 + s lambda)) H."""
        return (self.G / (1.0 + s * self.lam)) @ self.H

    def terms(self, B: np.ndarray, s: float) -> dict[str, float]:
        """T_n (without mu), T_g, and ||B A'(s)||_F^2, from r x d products only."""
        B = np.asarray(B, np.float64)
        BtB = B.T @ B
        GD = self.G / (1.0 + s * self.lam)
        Mg = (GD * self.lam) @ GD.T            # A' C_g A'^T   (H C_g H^T = Lambda)
        Mn = GD @ self._N @ GD.T               # A' C_n A'^T
        X = GD @ self.G.T                      # A' C_n A^T
        P_n = float(np.sum(BtB * (self.A @ self.Cn @ self.A.T)))
        A2 = GD @ self.H
        return {"T_n": float(np.sum(BtB * (Mn - X - X.T))) + P_n, "T_g": float(np.sum(BtB * Mg)),
                "N": float(np.sum(BtB * (A2 @ A2.T))), "P_n": P_n,
                "P_g": float(np.sum(BtB * (self.A @ self.Cg @ self.A.T)))}


def path_terms(factors: Mapping[str, tuple], cov_new: Mapping[str, np.ndarray], cov_guard: Mapping[str, np.ndarray],
               ss: Sequence[float], *, mu: Mapping[str, float] | None = None, mu_rel: float = 1e-3,
               keys: Sequence[str] | None = None) -> dict[str, Any]:
    """T_n(s), T_g(s) summed over modules for every s in ss (one decomposition per module), plus their ratios to S
    (delta_n = T_n / P_n(S), rho_g = T_g / P_g(S)). mu defaults to mu_rel tr(C_g) / d per module."""
    from wsp_cl import lora

    ss = np.asarray(ss, np.float64)
    Tn, Tg, Nn = np.zeros_like(ss), np.zeros_like(ss), np.zeros_like(ss)
    Pn = Pg = 0.0
    for k in keys or lora.sort_keys(factors):
        A, B = lora.pair(factors[k])
        Cg = np.asarray(cov_guard[k], np.float64)
        mu_k = float(mu[k]) if mu is not None else mu_rel * float(np.trace(Cg)) / Cg.shape[0]
        p = ModulePath(A, cov_new[k], Cg, mu_k)
        for j, s in enumerate(ss):
            t = p.terms(B, float(s))
            Tn[j] += t["T_n"]
            Tg[j] += t["T_g"]
            Nn[j] += mu_k * t["N"]
        Pn += t["P_n"]
        Pg += t["P_g"]
    return {"s": ss.tolist(), "T_n": Tn.tolist(), "T_g": Tg.tolist(), "mu_N": Nn.tolist(), "P_n_S": Pn, "P_g_S": Pg,
            "delta_n": (Tn / Pn).tolist() if Pn else None, "rho_g": (Tg / Pg).tolist() if Pg else None}
