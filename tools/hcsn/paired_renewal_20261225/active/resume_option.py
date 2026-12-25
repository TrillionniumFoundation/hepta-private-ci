"""Resume a stopped single-thread panel from completed rows. Check the exact shared prefix."""

import hashlib
import json
import os
import random
import sys
from pathlib import Path

import torch

import byte_net
import option_net
from byte_results import verify


def recover(path, checkpoint, output):
    torch.set_num_threads(1)
    body = Path(checkpoint).read_bytes()
    cached = json.loads(body)
    if (
        cached["text"] != byte_net.PREFIX
        or cached["device"] != "cpu"
        or cached["torch"] != str(torch.__version__)
    ):
        raise ValueError("profile")
    queue = []
    for s in option_net.HOST:
        order = option_net.ARMS.copy()
        random.Random(s + 348).shuffle(order)
        queue.extend((s, k) for k in order)
    rows = cached["records"]
    if [(r["seed"], r["method"]) for r in rows] != queue[: len(rows)]:
        raise ValueError("order")
    for r in rows:
        assert r["steps"] == 900 and r["parameters"] == 25568 and len(r["history"]) == 9
        positions = torch.randint(
            262145 - 64,
            (900, 16),
            generator=torch.Generator().manual_seed(r["seed"] + 3900),
        )
        assert (
            hashlib.sha256(positions.numpy().tobytes()).hexdigest() == r["index_digest"]
        )
        verify(r["test"])
        verify(r["test"]["confirmation"], 131072)
    prefix = byte_net.raw(path)
    passage = Path(path).read_bytes()[700000:831073]
    dest = Path(output).resolve()
    dest.mkdir(exist_ok=False)
    os.chdir(dest)
    original = byte_net.fit
    original_assess = byte_net.assess
    used = []

    def fit(name, seed, *args):
        if seed != 53 and len(used) < len(rows):
            r = rows[len(used)]
            if (seed, name) != queue[len(used)]:
                raise ValueError("unexpected schedule")
            used.append((seed, name))
            return r
        return original(name, seed, *args)

    @torch.inference_mode()
    def chunks(net, panel):
        if panel[1].numel() != 131072:
            return original_assess(net, panel)
        results = [
            original_assess(net, (x, y))
            for x, y in zip(panel[0].split(64), panel[1].split(64), strict=True)
        ]
        blocks = sum((r["blocks"] for r in results), [])
        return dict(
            n=sum(r["n"] for r in results),
            correct=sum(r["correct"] for r in results),
            blocks=blocks,
            bpb=sum(blocks) / len(blocks),
        )

    byte_net.fit = fit
    byte_net.assess = chunks
    try:
        out = option_net.run(prefix, passage, "cpu")
    finally:
        byte_net.fit = original
        byte_net.assess = original_assess
    assert used == queue[: len(rows)] and out["records"][: len(rows)] == rows
    out["resume"] = dict(
        original_sha=hashlib.sha256(body).hexdigest(),
        reused=len(rows),
        prior_load=cached["load"],
        prior_warmup=cached["warmup"],
        score_batch=64,
    )
    Path("option_cpu.json").write_text(
        json.dumps(out, separators=(",", ":"), allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    recover(*sys.argv[1:])
