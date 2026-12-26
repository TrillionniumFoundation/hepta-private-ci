"""Check off and on branches of a hard, label-conditioned writer, before routing."""

from pathlib import Path
import sys
import json
import torch

from external_suite import atomic
from vocab_model import Backbone, timer, digest
from universal_output import OutputGeometry
from relation_select import sha, dataset, pieces


def inputs(pool, record):
    i, j, y, t = record
    key, r, first = pieces(pool[i])
    other, q, second = pieces(pool[j])
    assert key == other and r != q
    return key, r, first + pool[i]["neighborhood_prompts"] + second


@torch.no_grad()
def run(folder, path, out):
    torch.set_num_threads(1)
    source = dataset(path)
    reg = Path("relation_ids.json")
    spec = json.loads(reg.read_text())
    assert sha(path) == spec["data"]
    capture = {}
    with timer(capture, "setup"):
        m = Backbone(folder)
        bank = OutputGeometry(m)
    base = dict(
        sources={
            p: sha(p)
            for p in [
                "relation_select.py",
                "relation_physical.py",
                "universal_output.py",
                "vocab_model.py",
            ]
        },
        ids=sha(reg),
        torch=str(torch.__version__),
        model=digest(bank.weight),
    )
    order = spec["dev"] + spec["test"]
    meta = (
        json.loads(out.read_text())
        if out.exists()
        else dict(**base, starts=[], rows=[])
    )
    assert all(meta[k] == v for k, v in base.items())
    rows = meta["rows"]
    assert [r["id"] for r in rows] == [r[0] for r in order[: len(rows)]]
    meta["starts"].append(dict(offset=len(rows), clock=capture))
    for rec in order[len(rows) :]:
        i, j, y, t = rec
        key, _, raw = inputs(source, rec)
        assert len(raw) == 16
        last = torch.tensor([len(m.encode(s)) - 1 for s in raw])
        idx = (torch.arange(len(raw)), last)
        clock = {}
        with timer(clock, "fit"):
            v, report = bank.solve(y)
        with timer(clock, "original"):
            base = m.run(raw, last_only=True)[-1]
        primary = base.argmax(-1)
        row = dict(
            id=i,
            other=j,
            clock=clock,
            original=primary.tolist(),
            known=bool(primary[0] == t),
            ok=report["feasible"],
            min_certificate=report.get("conservative"),
            norm=report.get("norm"),
        )
        if v is not None:

            def put(module, args):
                z = args[0].clone()
                z[idx] = bank.update(
                    z[idx], v, torch.ones(len(last), dtype=torch.float64)
                )
                return (z,)

            with timer(clock, "changed"):
                handle = m.norm.register_forward_pre_hook(put)
                try:
                    actual = m.run(raw, last_only=True)[-1]
                finally:
                    handle.remove()
            assert bool((actual.argmax(-1) == y).all())
            val = actual[:, y].clone()
            actual[:, y] = -torch.inf
            margin = float((val - actual.max(-1).values).min())
            assert margin >= 0.25
            row.update(min_margin=margin, vector=digest(v))
        rows.append(row)
        atomic(out, meta)
        print(len(rows), i, row["ok"], row.get("min_margin"), flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
