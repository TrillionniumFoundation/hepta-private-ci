import numpy as np
import scipy.linalg as sla

def time_o4(key):
    A = S_LORA_A(key).astype(np.float64)
    B = S_LORA_B(key).astype(np.float64)
    C = ACTS("guard_practice", key)["second"]
    C = (C + C.T) / 2
    w, U = np.linalg.eigh(C)
    w, U = np.clip(w[::-1], 0.0, None), np.ascontiguousarray(U[:, ::-1])
    cum, total = np.cumsum(w), float(w.sum())
    k = 0 if total <= 0 else min(int(np.searchsorted(cum, 0.9 * total * (1 - 1e-12))) + 1, w.size)
    Uk = U[:, :k]
    return B.astype(np.float32), (A - (A @ Uk) @ Uk.T).astype(np.float32)

def ridge_update(lam):
    out = {}
    for key in MODULES:
        if key in ("model.time_mlp_in", "model.time_mlp_out"):
            out[key] = time_o4(key)
            continue
        A = S_LORA_A(key).astype(np.float64)
        B = S_LORA_B(key)
        Cg = ACTS("guard_practice", key)["second"]
        Ca = ACTS("guard_practice_a", key)["second"]
        Cn = ACTS("newtask", key)["second"]
        # Give the confusable original-layout task explicit weight.
        Cguard = 0.75 * Cg + 0.25 * Ca
        M = Cn + lam * Cguard
        M = (M + M.T) / 2
        ridge = 1e-3 * np.trace(M) / M.shape[0]
        M.flat[::M.shape[0]+1] += ridge
        Ap = sla.solve(M, (A @ Cn).T, assume_a="pos").T
        out[key] = (B, Ap.astype(np.float32))
    return out

def build():
    return ridge_update(4.0)
