import numpy as np
import scipy.linalg as la

def ridge_update(lam=1.0):
    out = {}
    for key in MODULES:
        A = S_LORA_A(key).astype(np.float64)
        B = S_LORA_B(key)
        if key in ("model.time_mlp_in", "model.time_mlp_out"):
            C = ACTS("guard_practice", key)["second"]
            C = (C + C.T) / 2
            w, U = np.linalg.eigh(C)
            w, U = np.clip(w[::-1], 0.0, None), np.ascontiguousarray(U[:, ::-1])
            cum, total = np.cumsum(w), float(w.sum())
            k = 0 if total <= 0 else min(int(np.searchsorted(cum, 0.9 * total * (1 - 1e-12))) + 1, w.size)
            Uk = U[:, :k]
            Ap = A - (A @ Uk) @ Uk.T
        else:
            g = ACTS("guard_practice", key)
            a = ACTS("guard_practice_a", key)
            Cg = 0.25*a["second"] + 0.75*(g["n"]*g["second"]-a["n"]*a["second"])/(g["n"]-a["n"])
            Cn = ACTS("newtask", key)["second"]
            C = Cn + lam*Cg
            C = (C+C.T)*0.5
            C += np.eye(C.shape[0]) * (1e-3*np.trace(C)/C.shape[0])
            Ap = la.solve(C, (A@Cn).T, assume_a="pos").T
        out[key] = (B, Ap.astype(np.float32))
    return out

def build():
    return ridge_update(4.0)
