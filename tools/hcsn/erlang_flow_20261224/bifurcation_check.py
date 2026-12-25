"""Check the four closed-form transitions with AD tensors and a dense eigensolve."""

import json
import numpy as np
import torch
from cell import channels
from hopf import check


def verify(row):
    parameter = row["control"]
    mid = {k: sum(v) / 2 for k, v in row["bounds"].items()}
    m = mid["margin"]
    b = mid["b"]
    a = mid["a"]
    state = torch.tensor([b, a, b], dtype=torch.double)
    c0, p0, _ = channels(torch.tensor(m, dtype=torch.double))

    def evaluate(z, delta=0.0):
        x, y, h = z
        rate = mid["rate"] + delta * (parameter == "rate")
        c, p, j = channels(m - 3 * (x - h))
        c = c0 + (mid["call_weight"] + delta * (parameter == "call")) * (c - c0)
        p = p0 + (mid["put_weight"] + delta * (parameter == "put")) * (p - p0)
        return torch.stack(
            [
                0.75 * ((3 * c + 9 * p + 4 * y * j) / 16 - x),
                0.5 * (1 - y) - y * j,
                rate * (x - h),
            ]
        )

    assert evaluate(state).abs().max() < 1.0e-8
    derivatives = []
    fn = evaluate
    for _ in range(3):
        fn = torch.func.jacfwd(fn)
        derivatives.append(fn(state).numpy())
    J, H, T = derivatives
    lam, basis = np.linalg.eig(J)
    i = np.argmax(lam.imag)
    omega = lam[i].imag
    q = basis[:, i] / basis[0, i]
    left = np.linalg.inv(basis)[i, :] * basis[0, i]

    def bilinear(u, v):
        return np.einsum("ijk,j,k->i", H, u, v)

    b11 = np.linalg.solve(J, bilinear(q, q.conjugate()))
    b20 = np.linalg.solve(2j * omega * np.eye(3) - J, bilinear(q, q))
    t = np.einsum("ijkl,j,k,l->i", T, q, q, q.conjugate())
    l1 = (left @ (t - 2 * bilinear(q, b11) + bilinear(q.conjugate(), b20))).real / (
        2 * omega
    )

    def speed(d):
        mat = torch.func.jacfwd(lambda v: evaluate(v, d))(state).numpy()
        values = np.linalg.eigvals(mat)
        return values[np.argmax(values.imag)].real

    slope = (speed(0.00001) - speed(-0.00001)) / 0.00002
    errors = dict(
        real=abs(lam[i].real),
        omega=abs(omega - mid["omega"]),
        l1=abs(l1 - mid["l1"]),
        slope=abs(slope - mid["slope"]),
    )
    assert max(errors.values()) < 2.0e-6
    return dict(control=parameter, margin=m, errors=errors)


if __name__ == "__main__":
    print(json.dumps([verify(row) for row in check()], indent=2, allow_nan=False))
