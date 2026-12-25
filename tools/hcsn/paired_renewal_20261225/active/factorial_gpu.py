"""Matched native C++ experiments on a local CUDA device. All checkpoints stay local."""

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

import cuda_learn as runner

ARMS = ["hybrid", "cross", "sigcross", "sighybrid"]
SEEDS = [2161, 2179, 2203, 2213]
CONTROL = "c48fc1e9d95dab1b9d63e5502d2bcf3a9eb819f9ae5f5cbdf44d9293a37f1c4e"
MAIN = runner.SOURCE


def run(folder, save, binding):
    root = Path(folder)
    table = (root / "curve.json").read_bytes()
    text = (root / "prefix.txt").read_bytes()
    if (
        runner.digest((root / "factor.cu").read_bytes()) != CONTROL
        or runner.digest((root / "train_all.cu").read_bytes()) != MAIN
    ):
        raise ValueError("compilation revision")
    objects = {k: root / ("train_gpu.so" if k == "hybrid" else k + ".so") for k in ARMS}
    if [runner.digest(o.read_bytes()) for o in objects.values()] != binding:
        raise ValueError("unbound binary")
    summary = {
        "controls": CONTROL,
        "original": MAIN,
        "schedule": [],
        "runs": [],
        "repeat": {},
    }
    all_arrays = {}
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        for step, seed in enumerate([SEEDS[0], *SEEDS, SEEDS[0]]):
            shift = max(0, step - 1) % 4
            for k in ARMS[shift:] + ARMS[:shift]:
                runner.SOURCE = MAIN if k == "hybrid" else CONTROL
                runner.TRIALS = [seed]
                out = Path(tmp) / (k + str(step) + ".npz")
                runner.train(objects[k], table, text, out, 89)
                with np.load(out, allow_pickle=False) as a:
                    meta = json.loads(a["meta"].tobytes())
                    row = meta.pop("records")[0]
                    row["arm"] = k
                    row["step"] = step
                    row["device"] = meta
                    summary["schedule"].append([step, k, seed])
                    summary["runs"].append(row)
                    if step == 1:
                        for name in a.files:
                            if name != "meta":
                                all_arrays[k + "_" + name] = a[name]
                    if step == 5:
                        diffs = {}
                        for name in a.files:
                            if name == "meta":
                                continue
                            b = all_arrays[k + "_" + name]
                            err = np.abs(b.astype(float) - a[name])
                            diffs[name] = dict(
                                changed=int((err > 0).sum()),
                                max=float(err.max()),
                                rms=float(np.sqrt(np.mean(err * err))),
                            )
                        summary["repeat"][k] = diffs
                out.unlink()
    all_arrays["meta"] = np.frombuffer(
        json.dumps(summary, separators=(",", ":"), allow_nan=False).encode("ascii"),
        dtype="u1",
    )
    with open(save, "xb") as fh:
        np.savez_compressed(fh, **all_arrays)
    print(
        "finished",
        len(summary["runs"]),
        runner.digest(Path(save).read_bytes()),
        flush=True,
    )


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], sys.argv[3:])
