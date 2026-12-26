"""Materialize the first two accepted 17HP states and verify their full selection records."""

import argparse
import json
from pathlib import Path

import iterate as it
import numpy as np
import torch

w = it.w
v = it.v


def test(cache):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    src = cache / "update1" / "17HP" / "state_08.npz"
    with np.load(src, allow_pickle=False) as f:
        rec = json.loads(f["record"].item())
    d, b, z = it.pb.read(cache)
    model, frame = v.load_model(cache, d, "17H")
    if (
        rec["source"] != it.sources()
        or rec["parent"] != w.stamp(model)
        or rec["coefficient"] != 128
        or rec["name"] != "17HP"
    ):
        raise ValueError("different trial")
    out = cache / "replay17"
    out.mkdir(mode=0o700, exist_ok=True)
    now = v.appraise(model, frame, d, b, z)
    summary = it.summary(now)
    if summary != rec["initial"]:
        raise ValueError("training panel")
    mu = torch.zeros_like(it.vector(model))
    nu = torch.zeros_like(mu)
    eta = 0.0003
    rows = []
    for step in (1, 2):
        now, summary, row, eta = it.move(
            model, frame, d, (b, z), now, summary, 128, eta, mu, nu, step
        )
        if rec["trajectory"][step - 1] != row:
            raise ArithmeticError("replay")
        file = out / f"state{step}.npz"
        if not file.exists():
            w.save(model, file)
        if w.stamp(w.load(file, "H")) != w.stamp(model):
            raise ValueError("model mismatch")
        rows.append(
            {
                "step": step,
                "model": w.stamp(model),
                "file": w.rg.sha(file),
                "J": summary["J"],
                "argmax_J": summary["argmax_J"],
                "loss": summary["loss"],
            }
        )
        print(rows[-1], flush=True)
    with (out / "replay.json").open("x") as f:
        f.write(
            w.dump(
                {
                    "checkpoint": w.rg.sha(src),
                    "source": w.rg.sha(Path(__file__)),
                    "initial": rec["parent"],
                    "states": rows,
                }
            )
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cache", type=Path)
    test(**vars(p.parse_args()))
