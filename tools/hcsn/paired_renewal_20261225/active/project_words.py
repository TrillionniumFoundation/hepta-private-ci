"""Reprice 3072 full-vocabulary rows at fixed top-one gap and measure the least KL change."""

from pathlib import Path
import json, sys
import numpy as np
import torch
from kl_projection import project, one_score, residual, compare, reference, MARGIN
from projection_cache import restore
from relation_data import Corpus, sha
from relation_results import read, check
from soft_record import read_all
from universal_output import OutputGeometry
from vocab_model import Backbone, digest, timer
from amplitude import closed

ARMS = ["projection", "single", "first", "full"]
METRICS = ["kl", "max_abs", "tv", "margin", "p_target_new", "gain"]


def case(m, bank, x, v, y, old, idx, clock):
    with timer(clock, "scores"):
        base = m.head(m.norm(x)).double()
        assert torch.equal(
            base.argmax(1), torch.tensor(old["original"][idx].astype("int64"))
        )
    with timer(clock, "projection"):
        out, cap, count = project(base, y)
    with timer(clock, "sort"):
        ref, c2, _ = project(base, y, full=True)
    with timer(clock, "single"):
        direct = one_score(base, y)
    with timer(clock, "solve_amplitude"):
        frac, _, _ = closed(bank, x, y, v)
        assert torch.allclose(
            frac, torch.from_numpy(old["amplitude"][idx]), rtol=1e-10, atol=1e-10
        )
    with timer(clock, "first"):
        first = m.head(m.norm(bank.update(x, v, frac))).double()
    with timer(clock, "full"):
        full = m.head(m.norm(bank.update(x, v, torch.ones_like(frac)))).double()
    with timer(clock, "verify"):
        assert torch.equal(c2, cap) and torch.equal(ref, out)
        K = residual(base, out, y, cap)
        assert K.amax() < 1e-10
        active = base > cap
        active[:, y] = False
        touched = active.sum(1)
        data = torch.stack([compare(base, u, y) for u in (out, direct, first, full)], 1)
        assert all((z.argmax(1) == y).all() for z in (out, direct, first, full))
        assert (data[:, :2, 3] >= MARGIN - 1e-10).all() and (
            data[:, :, 3] >= 0.25
        ).all()
        assert (data[:, :, 0] >= -1e-12).all() and (
            data[:, 1, 0] >= data[:, 0, 0] - 1e-12
        ).all()
        for i, j in [(0, 3), (1, 2), (2, 1)]:
            mask = old["rate"][idx, :, 0].astype(bool)
            kl = old["kl"][idx, i, :, 0]
            assert np.allclose(
                np.where(mask, data[:, j, 0].numpy(), 0.0), kl, atol=2e-5, rtol=5e-5
            )
        # Check the precision change if the projected logits are returned as fp32.
        fp32 = compare(base, out.float().double(), y)
        assert fp32[:, 3].min() >= 0.25
        # A feasible row incurs exactly zero movement if already separated.
        a = base.clone()
        a[:, y] = -torch.inf
        original = base[:, y] - a.amax(1)
        assert torch.equal(out[original >= MARGIN], base[original >= MARGIN])
        return dict(
            data=data.numpy(),
            kkt=K.amax(0).numpy(),
            orig=original.numpy(),
            fp32=fp32[:, [0, 3]].numpy(),
            active=touched.numpy(),
            n=count,
        )


@torch.no_grad()
def run(small, path, cache, out):
    torch.set_num_threads(1)
    out.mkdir(exist_ok=True)
    tests = reference()
    clock = {}
    with timer(clock, "setup"):
        c = Corpus(small, path)
        m = Backbone(small)
        bank = OutputGeometry(m)
        hdr = read(cache / "header.json")
        check(hdr["sources"])
        assert digest(bank.weight) == hdr["model"]
        d, h, _ = read_all(Path("."))
    sources = [
        "PROJECTION_PLAN.md",
        "projection_cache.py",
        "kl_projection.py",
        "project_words.py",
        "soft_record.py",
        "gate_index.json",
        "vocab_model.py",
        "amplitude.py",
        "universal_output.py",
        "relation_data.py",
    ]
    fixed = dict(
        sources={k: sha(k) for k in sources},
        test=tests,
        arms=ARMS,
        metrics=METRICS,
        model=hdr["model"],
        torch=str(torch.__version__),
        margin=MARGIN,
    )
    p = out / "header.json"
    if p.exists():
        assert read(p)["fixed"] == fixed
    else:
        p.write_text(
            json.dumps(
                dict(fixed=fixed, clock=clock, cache=hdr["clock"]), allow_nan=False
            )
        )
    for i, rec in enumerate(c.records):
        dest = out / f"row_{i:03d}.npz"
        if not dest.exists():
            clock = {}
            with timer(clock, "restore"):
                x, v = restore(cache, c, i)
            row = case(m, bank, x, v, rec[2], d, i, clock)
            tmp = dest.with_suffix(".tmp.npz")
            np.savez_compressed(tmp, **row, id=rec[0], times=json.dumps(clock))
            tmp.replace(dest)
            if i % 16 == 0 or i == 191:
                print(i, row["n"], row["kkt"], row["data"][:, :, 0].mean(0), flush=True)
        else:
            with np.load(dest, allow_pickle=False) as a:
                assert int(a["id"]) == rec[0]


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
