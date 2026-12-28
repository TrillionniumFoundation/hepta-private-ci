import numpy as np
from scipy.linalg import solve

def build():
    out = {}
    for key in MODULES:
        A = S_LORA_A(key).astype(np.float64)
        B = S_LORA_B(key)
        if key.startswith("model.time_mlp_"):
            out[key] = (B * 0.0, A.astype(np.float32))
            continue
        Cn = ACTS("newtask", key)["second"]
        Cg = ACTS("guard_practice", key)["second"]
        Ca = ACTS("guard_practice_a", key)["second"]
        Cg = 0.75 * Cg + 0.25 * Ca
        C = Cn + 0.5 * Cg
        C = (C + C.T) / 2
        C += np.eye(C.shape[0]) * (1e-4 * np.trace(C) / C.shape[0])
        Ap = solve(C, Cn @ A.T, assume_a="pos").T
        out[key] = (B, Ap.astype(np.float32))
    return out
