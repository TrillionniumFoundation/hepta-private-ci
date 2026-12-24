"""Apply a frozen training-speaker selection. The final test never enters a writer or optimizer."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import process_time as tick

import torch
from shd_bench import SEEDS, model, fit
from progress_bench import features
from speech_choice import choose
from speech_projection import direct, initialize, train


def run(root, seeds):
    import chart_device as m

    torch.set_num_threads(1)
    rule = json.loads(Path("voice_rule.json").read_text())
    assert rule == choose(Path.cwd())
    x, y, e, z, h = features(root, "bands")
    base = m.Learnable(70).float()
    fit(model(base, m, "hcsn", 0), x[:32], y[:32], 0, 1)
    previous = json.loads(Path("speech_bands.json").read_text())["results"]

    @torch.no_grad()
    def score(net):
        net.eval()
        start = tick()
        logits = torch.cat([net(b) for b in e.split(256)])
        if not logits.isfinite().all():
            raise ArithmeticError("invalid model")
        pred = logits.argmax(-1)
        query = tick() - start
        same = pred == z
        return dict(
            query=query,
            correct=int(same.sum()),
            speakers=torch.bincount(h[same], minlength=12).tolist(),
            pred=sha256(pred.byte().numpy().tobytes()).hexdigest(),
        )

    result = []
    for seed in seeds:

        def fresh():
            return model(base, m, "hcsn", seed)

        def report(net, epoch):
            return score(net) if epoch in (rule["epoch"], 12) else {}

        def confirm(tag, r):
            checked = next(v for v in previous if v["method"] == tag and v["seed"] == seed)
            assert all(checked[k] == r[k] for k in ("correct", "pred", "speakers"))

        row = dict(seed=seed)
        for tag, i in (("original", 0), ("selected", rule["index"])):
            net = fresh()
            t = tick()
            direct(net, m, x, y, seed, i)
            row[tag] = dict(fit=tick() - t, **score(net))
        confirm("write", row["original"])
        for tag in ("warm", "bp"):
            net = fresh()
            t = tick()
            if tag == "warm":
                initialize(net, m, x, y, seed)
            trace = train(net, x, y, seed, report, tick() - t)
            row[tag] = [q for q in trace if "pred" in q]
        confirm("hcsn", row["bp"][-1])
        print(
            seed,
            row["original"]["correct"],
            row["selected"]["correct"],
            [q["correct"] for q in row["warm"]],
            [q["correct"] for q in row["bp"]],
            file=sys.stderr,
            flush=True,
        )
        result.append(row)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("seeds", nargs="+", type=int, choices=SEEDS)
    a = p.parse_args()
    print(json.dumps(run(a.root, a.seeds), allow_nan=False, separators=(",", ":")))
