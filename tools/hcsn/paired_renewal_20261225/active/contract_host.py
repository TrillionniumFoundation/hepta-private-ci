"""Run the 36 CPU fits one full model at a time and retain best checkpoints privately."""

import json
import random
import hashlib
import time
import sys
from pathlib import Path

import torch
import byte_net as core
from contract_sequence import ARMS, HOST, Market, DIGEST
from contract_table import coefficients, digest
from byte_results import verify


@torch.inference_mode()
def assess(net, panel):
    x, y = panel
    out = []
    for xx, yy in zip(x.split(32), y.split(32), strict=True):
        logits = net(xx)
        loss = torch.nn.functional.cross_entropy(
            logits.flatten(0, 1), yy.flatten(), reduction="none"
        ) / core.math.log(2)
        out.append(
            (
                loss.double().view(-1, 512).mean(1).tolist(),
                int((logits.argmax(-1) == yy).sum()),
            )
        )
    b = [z for r, _ in out for z in r]
    return dict(
        n=y.numel(), bpb=sum(b) / len(b), correct=sum(k for _, k in out), blocks=b
    )


def schedule(seeds):
    pairs = []
    for seed in seeds:
        names = ARMS.copy()
        random.Random(seed + 348).shuffle(names)
        pairs.extend((seed, n) for n in names)
    return pairs


def positions(seed):
    g = torch.Generator().manual_seed(seed + 3900)
    return digest(torch.randint(262145 - 64, (900, 16), generator=g))


def check(r, seed, name):
    assert (r["seed"], r["method"]) == (seed, name)
    assert r["index_digest"] == positions(seed) and r["steps"] == 900
    assert r["parameters"] == {"recency": 25152, "gru": 25408}.get(name, 25582)
    assert [v[0] for v in r["history"]] == list(range(100, 901, 100))
    assert [r["best"], r["validation"]] == min(r["history"], key=lambda x: x[1])[:2]
    assert all(
        r[f][0] <= 1.0e-5 and r[f][1] > 1.0e-7
        for f in ("causal_before", "causal_after")
    )
    verify(r["test"])
    verify(r["test"]["confirmation"], 131072)


def save(path, d):
    tmp = path.with_suffix(".incomplete")
    tmp.write_text(json.dumps(d, allow_nan=False, separators=(",", ":")) + "\n")
    tmp.replace(path)


def execute(text, dest):
    torch.set_num_threads(1)
    root = Path(dest)
    root.mkdir(exist_ok=True)
    meta = root / "contract_cpu.json"
    data = Path(text).read_bytes()
    assert hashlib.sha256(data).hexdigest() == core.FULL
    start = time.perf_counter()
    prefix = core.raw(text)
    second = data[700000:831073]
    assert hashlib.sha256(second).hexdigest() == DIGEST
    x = torch.tensor(list(second), dtype=torch.long)
    extra = x[:-1].view(-1, 64), x[1:].view(-1, 64)
    train, val, test = core.split(prefix, "cpu")
    base = dict(
        device="cpu",
        gpu=None,
        torch=str(torch.__version__),
        text=core.PREFIX,
        confirmation_text=DIGEST,
        check_device="cpu",
        check_sum=int(extra[0].sum()),
        cuda_reduction=sum(i * i for i in range(117)),
        coefficients=list(map(digest, coefficients())),
    )
    if meta.is_file():
        panel = json.loads(meta.read_text())
        if any(panel[k] != v for k, v in base.items()):
            raise ValueError("resume inputs")
    else:
        panel = {**base, "starts": [], "records": []}
    order = schedule(HOST)
    rows = panel["records"]
    for j, r in enumerate(rows):
        check(r, *order[j])
        assert hashlib.sha256((root / f"{j}.pt").read_bytes()).hexdigest() == r["file"]
    if len(rows) == len(order):
        return
    original = core.Net, core.assess
    obj = []

    def build(name):
        obj[:] = [Market(name)]
        return obj[0]

    core.Net, core.assess = build, assess
    try:
        prep = time.perf_counter() - start
        start = time.perf_counter()
        warm = tuple(z[:8] for z in val)
        for name in ARMS:
            core.fit(name, 53, train, warm, warm, 1, 1, "cpu")
        panel["starts"].append(
            dict(resumed=len(rows), prep=prep, warmup=time.perf_counter() - start)
        )
        save(meta, panel)
        for i in range(len(rows), len(order)):
            seed, name = order[i]
            print("start", i, seed, name, flush=True)
            r = core.fit(name, seed, train, val, test, 900, 100, "cpu")
            t = time.perf_counter()
            r["test"]["confirmation"] = assess(obj[0], extra)
            r["test"]["confirmation_time"] = time.perf_counter() - t
            check(r, seed, name)
            file = root / f"{i}.pt"
            torch.save(obj[0].state_dict(), file)
            r["file"] = hashlib.sha256(file.read_bytes()).hexdigest()
            rows.append(r)
            save(meta, panel)
            print("complete", i, r["validation"], r["wall"], flush=True)
    finally:
        core.Net, core.assess = original


if __name__ == "__main__":
    execute(*sys.argv[1:])
