import numpy as np
import scipy.linalg as la

def build_ridge(strength):
    out = {}
    for key in MODULES:
        A = S_LORA_A(key).astype(np.float64)
        B = S_LORA_B(key)
        guard = ACTS("guard_practice", key)
        C = guard["second"]
        if key in ("model.time_mlp_in", "model.time_mlp_out"):
            C = (C + C.T) / 2
            w, U = np.linalg.eigh(C)
            w, U = np.clip(w[::-1], 0.0, None), np.ascontiguousarray(U[:, ::-1])
            total = float(w.sum())
            k = 0 if total <= 0 else min(int(np.searchsorted(np.cumsum(w), 0.9 * total * (1 - 1e-12))) + 1, w.size)
            Uk = U[:, :k]
            mapped = A - (A @ Uk) @ Uk.T
        else:
            tier_a = ACTS("guard_practice_a", key)
            anchor = (guard["n"] * C - tier_a["n"] * tier_a["second"]) / (guard["n"] - tier_a["n"])
            Cg = 0.25 * tier_a["second"] + 0.75 * anchor
            Cn = ACTS("newtask", key)["second"]
            ridge = 0.001 * np.trace(Cg) / Cg.shape[0]
            system = Cn + strength * Cg + ridge * np.eye(Cg.shape[0])
            mapped = la.solve(system, (A @ Cn).T, assume_a="pos").T
        out[key] = (B, mapped.astype(np.float32))
    return out

def build():
    return build_ridge(3.0)
