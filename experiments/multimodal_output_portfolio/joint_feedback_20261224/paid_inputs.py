"""Encode the four actually observed public increments. The data preparation step knows labels."""
import os
import time
import json
from pathlib import Path

from pooled import grammar
from tree_exit_eval import samples, panel_for, NAMES
from tree_policy import read, np, digest, check_sources, require, torch
from tree_safe_eval import codes


def prepare(data, thresholds):
    # Translate the public grammar index only to the current permitted colors.
    x = data.astype(np.int64)
    idx = x[:, 0]+256*x[:, 1]
    mask = grammar()[0][idx]
    colors = mask@[1, 2, 4, 8]
    signals = np.stack(((x[:, 2]+256*x[:, 3])/65535., x[:, 13]/255.,
                        np.expm1(x[:, 19]/255.*np.log(1001.))/1000., x[:, 15]/255.), 1)
    bits = signals.astype(np.float32) > np.asarray(thresholds, np.float32)
    tag = np.broadcast_to(np.arange(4), colors.shape).copy()
    tag[:, 0] = idx//4000
    obs = (tag*32+2*colors+bits).astype(np.uint8)
    require((obs < 128).all(), "range")
    return obs


def run(root, home):
    start = time.monotonic()
    torch.set_num_threads(1)
    frozen = read("paid-export.json")
    check_sources(frozen)
    inputs = samples(root)
    panels = {}
    for k in NAMES:
        raw = inputs[k][0]
        signal = prepare(raw, read("tree-cpu.json")["thresholds"])
        old = panel_for(inputs["train"][0], raw)
        key = signal[:, 0].astype(int)
        for t, keys in enumerate(codes(old)):
            if t:
                key = key*32+signal[:, t]%32
            require(np.array_equal(key, np.array(keys)[old.tree.raw[t]]), "public bit codes")
        dst = home/f"{k}.bin"
        with dst.open("xb") as f:
            f.write(signal.tobytes())
        panels[k] = dict(n=len(raw), bytes=dst.stat().st_size, sha=digest(dst))
    files = ("paid_inputs.py", "tree_exit_eval.py", "tree_reserve.py", "tree-cpu.json", "paid-export.json")
    with Path("paid-inputs.json").open("x") as f:
        json.dump(dict(sources={k:digest(k) for k in files}, groups=panels,
                       seconds=time.monotonic()-start), f, sort_keys=True, indent=2)
        f.write("\n")


if __name__ == "__main__":
    os.umask(0o077)
    run(Path(os.environ["GRID_ROOT"]), Path(os.environ["PAID_HOME"]))
