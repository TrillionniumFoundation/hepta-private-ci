"""Separate raw pressure, active interior, end knots, and clipped tails."""

import torch
from pathlib import Path
from hashlib import sha256
import json
import contract_table as tab
from contact_contract import physical, deployment


def collect(u, t, table=None):
    f = u.clone().requires_grad_()
    q = t.clone().requires_grad_()
    if table is None:
        h, m = physical(f, q)
    else:
        h, m = tab.fast(f.float(), q.float(), *table)
    out = {}
    for name, v in zip(
        ["pressure", "first", "second"], [h, *tab.pair(h, m)], strict=True
    ):
        a, b = torch.autograd.grad(v.sum(), [f, q], retain_graph=True)
        out.update({name: v.detach(), name + "_u": a, name + "_t": b})
    return out


def main():
    torch.set_num_threads(1)
    z = torch.linspace(tab.START, tab.END, 4097, dtype=torch.float64)
    z = torch.cat(
        [
            z,
            z.new_tensor([-50.0, -1.25001, -1.24999, 30.74999, 30.75001, 200.0]),
            torch.linspace(-1 / 32, 1 / 32, 513, dtype=z.dtype),
        ]
    )
    x, y = torch.meshgrid(z, torch.linspace(-1, 1, 41, dtype=z.dtype), indexing="ij")
    ref = collect(x, y)
    groups = dict(
        active=(ref["pressure"] > 0) & (x > tab.START) & (x < tab.END),
        interior=(x > tab.START) & (x < tab.END),
        edge=(x == tab.START) | (x == tab.END),
        contact=x == 0,
        tail=(x < tab.START) | (x > tab.END),
        full=x == x,
    )
    results = {}
    for k, m in deployment().items():
        if k == "two_cells":
            continue
        v = collect(x, y, m)
        rows = {}
        for g, mask in groups.items():
            scores = {}
            for f in ref:
                e = (v[f] - ref[f]).abs()[mask]
                j = int(e.argmax())
                scores[f] = [float(e[j]), float(x[mask][j]), float(y[mask][j])]
            rows[g] = dict(count=int(mask.sum()), peak=scores)
        results[k] = rows
    src = [
        "contact_contract.py",
        "contact_edges.py",
        "contract_table.py",
        "abandonment.py",
        "amount_pair.py",
        "../quotes.py",
    ]
    return dict(
        source={f: sha256(Path(f).read_bytes()).hexdigest() for f in src},
        version=str(torch.__version__),
        results=results,
    )


if __name__ == "__main__":
    print(json.dumps(main(), allow_nan=False, separators=(",", ":")))
