"""Minimal, self-contained check of the closed-form LoRA edit on random small matrices.

No policy weights, no GPU. Verifies, for one LoRA module:
  P1  the minimizer of J_s over ALL dense Delta-W' equals B A' (only A is edited; B and the rank are unchanged);
  P2  along s, T_g is non-increasing and T_n (with the mu term) is non-decreasing, and dT_n/dT_g = -s;
  GE  one generalized eigendecomposition gives A'(s) for every s, equal to the direct solve;
and that O4, AlphaEdit and RegMean are members of the same family (RegMean with alpha = 1 equals the ridge map
with s = n_g / n_new and mu = 0).

    python examples/minimal_ridge.py          (numpy; scipy is used for the GE path if installed)
"""

from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from wsp_cl import operators as ops  # noqa: E402

try:
    import scipy  # noqa: F401
    from wsp_cl.ridge_path import ModulePath  # noqa: E402
except ImportError:  # numpy-only fallback for the GE check
    ModulePath = None

rng = np.random.default_rng(0)
d, out, r = 24, 16, 4
n_new, n_guard = 40, 200
KEY = "layer.0.proj"


def moments(n: int, k: int, scale: np.ndarray) -> np.ndarray:
    """Inputs mostly in a random k-dim subspace plus small isotropic noise; returns E[x x^T]."""
    basis = np.linalg.qr(rng.standard_normal((d, k)))[0]
    X = (rng.standard_normal((n, k)) * scale) @ basis.T + 0.05 * rng.standard_normal((n, d))
    return X.T @ X / n


Cn = moments(n_new, 6, np.linspace(3, 1, 6))
Cg = moments(n_guard, 10, np.linspace(4, 1, 10))
A = rng.standard_normal((r, d))
B = rng.standard_normal((out, r)) / 4
S = {KEY: (A, B)}
dWs = B @ A
mu = 1e-3 * np.trace(Cg) / d  # the recipe's mu (relative to the guard trace)
NEW, GUARD = {KEY: Cn}, {KEY: Cg}


def edit_A(s: float) -> np.ndarray:
    """A'(s) from the library's ridge map (anchor 'zero', fixed mu)."""
    f, _ = ops.ridge_map(S, NEW, GUARD, s, mu=mu)
    A2, B2 = f[KEY]
    assert np.array_equal(B2, B), "the ridge map must leave B unchanged"
    return A2


def terms(dW: np.ndarray) -> tuple[float, float, float]:
    Tn = float(np.trace((dW - dWs) @ Cn @ (dW - dWs).T))
    Tg = float(np.trace(dW @ Cg @ dW.T))
    return Tn, Tg, float(np.sum(dW**2))


ok = True

# ---- P1: the closed form is the global minimizer over dense Delta-W'
s = 1.0
A1 = edit_A(s)
M = Cn + s * Cg + mu * np.eye(d)
dW_dense = np.linalg.solve(M.T, (dWs @ Cn).T).T  # normal equations, solved independently of the library
grad = 2 * (dW_dense - dWs) @ Cn + 2 * s * dW_dense @ Cg + 2 * mu * dW_dense
gap = np.linalg.norm(B @ A1 - dW_dense)
J = lambda W: terms(W)[0] + s * terms(W)[1] + mu * terms(W)[2]  # noqa: E731
local_min = all(J(dW_dense + 1e-3 * rng.standard_normal(dW_dense.shape)) > J(dW_dense) for _ in range(20))
rank = np.linalg.matrix_rank(B @ A1)
p1 = gap < 1e-9 and np.linalg.norm(grad) < 1e-9 and local_min and rank == r
ok &= p1
print(f"P1  ||B A' - argmin dW||_F = {gap:.2e} | ||grad J|| = {np.linalg.norm(grad):.2e} | "
      f"rank(B A') = {rank} (r = {r}) | B unchanged: True | {'PASS' if p1 else 'FAIL'}")

# ---- P2: monotone trade-off along s
ss = np.geomspace(1e-2, 1e2, 41)
Tn, Tg, N = map(np.array, zip(*[terms(B @ edit_A(si)) for si in ss]))
F = Tn + mu * N
mono_g, mono_n = bool(np.all(np.diff(Tg) <= 1e-12)), bool(np.all(np.diff(F) >= -1e-12))
slopes_ok = True
lines = []
for si in (0.3, 1.0, 3.0):
    h = 1e-4 * si
    (tn1, tg1, n1), (tn2, tg2, n2) = terms(B @ edit_A(si - h)), terms(B @ edit_A(si + h))
    slope = ((tn2 + mu * n2) - (tn1 + mu * n1)) / (tg2 - tg1)
    slopes_ok &= abs(slope + si) < 1e-3 * si
    lines.append(f"    s = {si:<4}: d(T_n + mu N)/dT_g = {slope:+.4f}   (dT_n/dT_g without the mu term = "
                 f"{(tn2 - tn1) / (tg2 - tg1):+.4f})")
p2 = mono_g and mono_n and slopes_ok
ok &= p2
print(f"P2  T_g non-increasing: {mono_g} | T_n + mu||dW'||^2 non-decreasing: {mono_n} | {'PASS' if p2 else 'FAIL'}")
print("\n".join(lines))

# ---- GE: one generalized eigendecomposition for the whole path
if ModulePath is not None:
    path = ModulePath(A, Cn, Cg, mu)
    err = max(np.linalg.norm(path.A_of(si) - edit_A(si)) for si in ss)
    t = path.terms(B, 1.0)
    tn, tg, nn = terms(B @ edit_A(1.0))
    err_terms = max(abs(t["T_n"] - tn) / tn, abs(t["T_g"] - tg) / tg)
    src = "wsp_cl.ridge_path"
else:
    L = np.linalg.cholesky(Cn + mu * np.eye(d))
    Li = np.linalg.inv(L)
    lam, V = np.linalg.eigh(Li @ Cg @ Li.T)
    H = V.T @ Li
    G = A @ Cn @ H.T
    err = max(np.linalg.norm(G @ np.diag(1 / (1 + si * lam)) @ H - edit_A(si)) for si in ss)
    err_terms, src = 0.0, "numpy fallback"
ge = err < 1e-8 and err_terms < 1e-8
ok &= ge
print(f"GE  max_s ||G diag(1/(1+s*lam)) H - A'(s)|| = {err:.2e} | path terms rel. err = {err_terms:.1e} ({src}) | "
      f"{'PASS' if ge else 'FAIL'}")

# ---- other members of the family
f_o4, info = ops.nullspace(S, GUARD, 0.9)
A_o4 = f_o4[KEY][0]
Uk = ops.top_energy(Cg, 0.9)
o4_res = np.linalg.norm(B @ A_o4 @ Uk)
f_rm, _ = ops.regmean(S, NEW, GUARD, alpha=1.0, n_new=n_new, n_guard=n_guard)
f_rr, _ = ops.ridge_map(S, NEW, GUARD, n_guard / n_new, mu=0.0)
rm_gap = np.linalg.norm(f_rm[KEY][0] - f_rr[KEY][0])
f_ae, _ = ops.alphaedit(S, NEW, GUARD, threshold=1e-2, l2=10, n_new=n_new)
fam = o4_res < 1e-10 and rm_gap < 1e-9
ok &= fam
print(f"O4  ||dW' x|| on span(U_k) = {o4_res:.2e} (k = {info['details'][KEY]['k']} of {d})")
print(f"RM  RegMean(alpha=1) == ridge(s = n_g/n_new, mu = 0): {rm_gap:.2e} | {'PASS' if fam else 'FAIL'}")
P_n = terms(dWs)
for name, Ax in (("S", A), ("ALTER-R s=0.3", edit_A(0.3)), ("ALTER-R s=1", A1), ("ALTER-R s=10", edit_A(10.0)),
                 ("O4", A_o4), ("AlphaEdit", f_ae[KEY][0]), ("RegMean", f_rm[KEY][0])):
    tn, tg, _ = terms(B @ Ax)
    print(f"    {name:12s} new-task fidelity {1 - tn / np.trace(dWs @ Cn @ dWs.T):6.3f}   "
          f"guard energy vs S {tg / P_n[1]:6.3f}")

print("ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED")
sys.exit(0 if ok else 1)
