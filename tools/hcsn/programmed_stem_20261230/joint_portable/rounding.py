"""Independent F64 library products versus the prescribed scalar summation order."""
import json
import numpy as np
from kernels import load, ordered, SIZES, response, gate, check


def inspect(tier):
    m, t, q, inv, coeff = load(tier)
    _, alpha, beta, scale, _, _ = coeff
    d = len(q)
    report = {}
    for name in ["encoded", "gate", "out"]:
        report[name] = dict(count=0, f64_diff=0, f32_diff=0, abs_max=0., samples=[])

    def compare(name, i, r, x, y):
        # Each difference is given relative to the deterministic ordered sum.
        s = report[name]
        s["count"] += x.size
        s["f64_diff"] += int(np.count_nonzero(x.view("u8") != y.view("u8")))
        s["abs_max"] = max(s["abs_max"], float(abs(x-y).max()))
        u = x.astype("<f4").view("<u4")
        v = y.astype("<f4").view("<u4")
        indices = np.argwhere(u != v)
        s["f32_diff"] += len(indices)
        for j,k in indices[:max(0, 64-len(s["samples"]))]:
            s["samples"].append([i, r+int(j), int(k), int(u[j,k]), int(v[j,k])])

    for i in range(len(t)):
        a = response(t[i], inv, scale, ordered)
        b = response(t[i], inv, scale, np.matmul)
        compare("encoded", i, 0, a, b)
        g = gate(i, d, alpha, beta)
        compare("gate", i, 0, ordered(g, q[:, :32].T), g @ q[:, :32].T)
        # Match the original unblocked outer product in the comparison only.
        full = q[:, 32:] @ b
        for r in range(0, d, 128):
            compare("out", i, r, ordered(q[r:r+128, 32:], a), full[r:r+128])
        del full
    return report


if __name__ == "__main__":
    print(json.dumps({k: inspect(k) for k in SIZES}, sort_keys=True, indent=2))
