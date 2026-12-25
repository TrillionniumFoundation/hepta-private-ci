"""Predict before reading any simulated measurements. Differentiate the last two drives."""

from pathlib import Path
import json
import torch
import renewal_control as ctrl
import renewal_correction as q


def evaluate(state, u, final, n):
    x = u.clone().requires_grad_()
    v = final.clone().requires_grad_()
    a = q.step(state, x, n)
    b = q.step(a, v, n)
    corrected = q.objective(b, "b")

    def read(y, keep=False):
        d, e = torch.autograd.grad(y.sum(), (x, v), retain_graph=keep)
        return torch.stack((y, d, e), -1).detach().tolist()

    return read(b.b, True), read(corrected)


def run(sizes=ctrl.NSET, times=ctrl.LENGTHS):
    torch.set_num_threads(1)
    grid = [(n, z) for n in sizes for z in ctrl.SHIFTS]
    n, z = torch.tensor(grid, dtype=torch.double).T
    state = q.start(torch.full_like(n, 0.5))
    results = []
    for k, (u, A, query) in enumerate(ctrl.reference(times)):
        x = torch.full_like(n, u)
        if query:
            center, sd = query
            final = center - z * sd / n.sqrt()
            plain, new = evaluate(state, x, final, n)
            for p, (N, s) in enumerate(grid):
                results.append(
                    dict(
                        n=N,
                        t=k + 2,
                        scale=s,
                        spread=sd / N**0.5,
                        final=float(final[p]),
                        plain=plain[p],
                        corrected=new[p],
                    )
                )
        state = q.step(state, x, n)
        r, s, t = state.cov
        assert torch.all((r >= 0) & (t >= 0) & (r * t >= s * s - 1.0e-16))
    return results


if __name__ == "__main__":
    rows = run()
    print(len(rows), rows[0], rows[-1])
    Path("renewal_predict.json").write_text(
        json.dumps(rows, separators=(",", ":"), allow_nan=False) + "\n"
    )
