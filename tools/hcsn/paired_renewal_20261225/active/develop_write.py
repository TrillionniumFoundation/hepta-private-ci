"""Development-only screening. No test outcomes are read."""

import json
from pathlib import Path
import sys

import torch
from bench import build
from block_write import train
from sensors import data

CASES = [
    ((0.5, 1.4), (0.001, 0.1), 0.01),
    ((0.5, 1.4), (0.001, 0.1), 0.001),
    ((0.5, 1.4), (0.001, 0.1), 0.1),
    ((0.3, 0.8, 1.4, 2.1), (0.001, 0.03, 0.3), 0.01),
    ((0.3, 0.8, 1.4, 2.1), (0.001, 0.03, 0.3), 0.1),
    ((1.4,), (0.001,), 0.01),
]
if __name__ == "__main__":
    torch.set_num_threads(1)
    xy, val, _, _ = data("cpu", Path(sys.argv[1]).read_bytes())
    results = []
    with torch.inference_mode():
        for scales, regs, penalty in CASES:
            r = train(
                build("hx_write", 113, "cpu"),
                xy,
                val,
                scales,
                regs,
                verify=True,
                select_penalty=penalty,
            )
            results.append(dict(scales=scales, regs=regs, penalty=penalty, **r))
            print(
                r["hits"],
                round(r["seconds"], 3),
                [l["error"] for l in r["layers"]],
                flush=True,
            )
    Path(sys.argv[2]).write_text(
        json.dumps(results, allow_nan=False, separators=(",", ":")) + "\n"
    )
