"""Restart a small real training batch with both optimizer moments."""

import argparse
import json
import tempfile
from pathlib import Path

import numpy as np
import torch

import iterate as it

w = it.w
v = it.v
pb = it.pb


def replay(net, frame, d, b, z, k, parent, root):
    panel = v.appraise(net, frame, d, b, z)
    s = it.summary(panel)
    g, h = torch.zeros_like(it.vector(net)), torch.zeros_like(it.vector(net))
    first, stats, row, rate = it.move(
        net, frame, d, (b, z), panel, s, k, 0.0003, g, h, 1
    )
    score = it.summary(v.appraise(net, frame, d, b, z))
    if score != stats:
        raise ArithmeticError("uncommitted weights")
    with tempfile.TemporaryDirectory(dir=root) as temp:
        path = Path(temp)
        history = {
            "source": it.sources(),
            "parent": parent,
            "name": path.name,
            "trajectory": [row],
            "at": w.stamp(net),
            "eta": rate,
            "current": stats,
        }
        it.checkpoint(path, 1, net, g, h, history)
        normal, normal_s, nrow, nr = it.move(
            net, frame, d, (b, z), first, stats, k, rate, g, h, 2
        )
        wanted = w.stamp(net)
        n = w.fg.Grid("H", 0).eval()
        a, c = torch.zeros_like(g), torch.zeros_like(h)
        recovered = it.restore(path, n, a, c, it.sources(), parent)
        if recovered != history:
            raise ArithmeticError("metadata")
        other = v.appraise(n, frame, d, b, z)
        recovered_s = it.summary(other)
        if recovered_s != stats:
            raise ArithmeticError("reconstructed policy")
        replayed, s2, row2, r2 = it.move(
            n, frame, d, (b, z), other, recovered_s, k, rate, a, c, 2
        )
        if not (
            row2 == nrow
            and r2 == nr
            and s2 == normal_s
            and torch.equal(a, g)
            and torch.equal(c, h)
            and w.stamp(n) == wanted
            and it.summary(replayed) == it.summary(normal)
        ):
            raise ArithmeticError("restart trajectory")
        return {
            "gradient_coefficient": k,
            "kept": [row["kept"], row2["kept"]],
            "identity": wanted,
            "loss": [s["loss"], stats["loss"], s2["loss"]],
            "J": [s["J"], stats["J"], s2["J"]],
            "eta": r2,
        }


def main(cache):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    data, b, z = pb.read(cache)
    ix = np.arange(64) * 34
    idx = (2 * ix[:, None] + np.arange(2)).flatten()
    panel = {k: v[ix] for k, v in data.items()}
    results = []
    net, frame = v.load_model(cache, data, "71H")
    parent = w.stamp(net)
    x = it.vector(net)
    for k in (0, 128):
        it.assign(net, x)
        results.append(replay(net, frame, panel, b[idx], z[idx], k, parent, cache))
    print(results)
    with (it.HERE / "restart_v1.json").open("x") as out:
        print(
            json.dumps(
                {
                    "code": it.sources(),
                    "test": w.rg.sha(Path(__file__)),
                    "initial": parent,
                    "rows": len(idx),
                    "replayed": results,
                },
                sort_keys=True,
            ),
            file=out,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cache", type=Path)
    main(**vars(p.parse_args()))
