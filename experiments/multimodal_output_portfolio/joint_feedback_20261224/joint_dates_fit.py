"""Full-population adjoints for the two calibration environments, updated together."""
import argparse
import json
import os
from pathlib import Path
import time
import numpy as np
import torch

from dates_opt import Process
from av_data import digest, dump
from av_stage import check
from joint_dates import STEPS, Generator, backward, evaluate, tasks, tensors
from joint_dates_data import training
from resource_opt import require


def history(model, envs, grad):
    rows, errors = {}, {}
    for key, (law, batch) in envs.items():
        y, loss, cost, *_ = evaluate(model, batch)
        v, adj = law.value(y, model.risk)
        rows[key] = dict(value=v, fixed=law.value(y, "fixed")[0], forward=law.value(y, "forward")[0],
                         cost=(law.w @ cost).tolist(), peak=cost.max(),
                         loss=(law.w @ loss.mean(1)).tolist())
        if grad:
            errors[key] = backward(model, batch, y, adj/len(envs))
    return rows, errors


def fit(root, job, meta, envs):
    begin = time.perf_counter()
    config = dict(tasks())[job]
    net = Generator(config, meta["scale"])
    initial = {k: p.detach().clone() for k, p in net.named_parameters()}
    opt = torch.optim.Adam(net.parameters(), lr=.003, foreach=False)
    saved = {}
    replay = 0.
    gradients = []
    for step in range(STEPS[-1]+1):
        opt.zero_grad(set_to_none=True)
        scores, diffs = history(net, envs, step < STEPS[-1])
        if diffs:
            replay = max(replay, *diffs.values())
        if step in STEPS:
            row = dict(scores=scores, value=np.mean([v["value"] for v in scores.values()]),
                       changed={k: int((p.detach() != initial[k]).sum()) for k, p in net.named_parameters()})
            if step == STEPS[-1]:
                file = root/"joint-dates"/(job+".pt")
                torch.save(net.state_dict(), file)
                row["table"] = digest(file)
            saved[str(step)] = row
        if step == STEPS[-1]:
            break
        require(all(p.grad is not None and torch.isfinite(p.grad).all() for p in net.parameters()),
                "gradient")
        norm = float(torch.nn.utils.clip_grad_norm_(net.parameters(), 1., error_if_nonfinite=True))
        gradients.append(norm)
        opt.step()
    result = dict(history=saved, seconds=time.perf_counter()-begin, replay=replay,
                  dimensions=sum(p.numel() for p in net.parameters()),
                  gradients=gradients, label=job, source=sources())
    dump(root/"joint-dates"/(job+".json"), result)
    print(job, round(saved["0"]["value"], 7), round(saved["16"]["value"], 7),
          round(result["seconds"], 2), flush=True)


def sources():
    return {k: digest(k) for k in ("JOINT_DATES.md", "joint_dates.py", "joint_dates_fit.py",
                                  "joint_dates_data.py", "joint-dates-data.json", "dates_opt.py",
                                  "dates_data.py", "av_data.py", "downside.py", "resource_opt.py")}


def worker(root, index, workers):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    check(root/"hx")
    meta = json.loads(Path("joint-dates-data.json").read_bytes())
    envs = {label: (Process(data), tensors(label, obs))
            for label, data, obs in training(root, meta)}
    require(0 <= index < workers, "offset")
    for job in list(dict(tasks()))[index::workers]:
        fit(root, job, meta, envs)


def freeze(root):
    rows = {}
    for key, _ in tasks():
        row = json.loads((root/"joint-dates"/(key+".json")).read_bytes())
        require(row.pop("source") == sources() and row.pop("label") == key and
                digest(root/"joint-dates"/(key+".pt")) == row["history"]["16"]["table"], "state")
        rows[key] = row
    require(len({r["dimensions"] for r in rows.values()}) == 1, "capacity")
    dump(Path("joint-dates-freeze.json"), dict(models=rows, torch=torch.__version__,
         method="CPU float64, full-population Adam", sources=sources(), hx=check(root/"hx")))
    print(len(rows), max(r["replay"] for r in rows.values()))


if __name__ == "__main__":
    os.umask(0o077)
    root = Path(os.environ["AV_CACHE"])
    ap = argparse.ArgumentParser()
    ap.add_argument("--worker", nargs=2, type=int)
    args = ap.parse_args()
    if args.worker:
        worker(root, *args.worker)
    else:
        freeze(root)
