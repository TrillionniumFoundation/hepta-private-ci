"""Locked SHD comparison for both archived clocks."""

from pathlib import Path
from time import perf_counter as now, process_time
import json
import sys
import random
import torch
from hearing import Hear, BP, SEEDS, evaluate, train_bp, all_features
from hear_blocks import write
from hear_search import inputs, load

ARMS = [
    "time",
    "space",
    "group",
    "independent",
    "flat",
    "restart",
    "linear",
    "bp",
    "attention",
    "lif",
]


def model_for(name, seed):
    return Hear(
        "pair" if name in ["time", "space", "group", "independent"] else name, seed
    )


def fit(m, name, tr, val, seed, small=False):
    if small:
        tr = tuple(t[:512] for t in tr)
        val = tuple(t[:256] for t in val)
    t = now()
    c = process_time()
    if name in BP:
        report = train_bp(m, tr, val, seed, 1 if small else 12)
    else:
        report = write(
            m, tr, val, "time" if name in ("restart", "flat") else name, 0.45
        )
        if any(p.grad is not None for p in m.parameters()):
            raise ValueError("unexpected gradients")
    report.update(
        process=process_time() - c,
        wall=now() - t,
        parameters=sum(p.numel() for p in m.parameters()),
    )
    return report


def run(path, dst):
    torch.set_num_threads(1)
    start = now()
    tr, val, test, who, altered = inputs(load(path, True), "smooth")
    sizes = [len(y) for x, y in (tr, val, test)]
    assert sizes == [7158, 998, 2264]
    count = [int((who == i).sum()) for i in (4, 5)]
    assert count == [900, 940]
    data = dict(
        clock=Path(path).name,
        torch=torch.__version__,
        sizes=sizes,
        prep=now() - start,
        records=[],
    )
    start = now()
    for name in ARMS:
        fit(model_for(name, 53), name, tr, val, 53, True)
    data["warmup"] = now() - start
    for seed in SEEDS[:3]:
        order = ARMS.copy()
        random.Random(seed + 13).shuffle(order)
        for arm in order:
            m = model_for(arm, seed)
            info = fit(m, arm, tr, val, seed)
            with torch.inference_mode():
                m.eval()
                score = int((all_features(m, val[0]).argmax(1) == val[1]).sum())
                if score != max(a for a, t in info["history"]):
                    raise ArithmeticError("retained head")
                result = evaluate(m, test, who, altered)
            if arm not in BP:
                for prior in data["records"]:
                    if (
                        prior["arm"] == arm
                        and prior["decisions"] != result["decisions"]
                    ):
                        raise ArithmeticError("repeat")
            data["records"].append(
                dict(arm=arm, seed=seed, valid=score, **info, **result)
            )
            print(
                data["clock"],
                seed,
                arm,
                score,
                result["new"],
                result["official"],
                round(info["wall"], 2),
                flush=True,
            )
            dst.write_text(
                json.dumps(data, allow_nan=False, separators=(",", ":")) + "\n"
            )


if __name__ == "__main__":
    for key in ["mass", "bins"]:
        run(Path(sys.argv[1]) / (key + ".npz"), Path("shd_" + key + ".json"))
