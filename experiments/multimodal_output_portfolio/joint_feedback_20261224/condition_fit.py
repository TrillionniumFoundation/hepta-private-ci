"""Full-population paired fits including the exact initial quadrant of JOINT_DATES."""
import argparse
import json
import os
from pathlib import Path
import time
import torch

from av_data import digest, dump
from av_stage import check
from condition import Controlled, intercepts, tasks
from dates_opt import Process
from joint_dates import tensors
from joint_dates_data import training
from joint_dates_fit import history, sources as original
from resource_opt import require


def sources():
    return {**original(), **{k: digest(k) for k in (
        "joint-dates-freeze.json", "condition.py", "condition_fit.py", "dates-freeze.json",
        "CONDITION.md")}}


def fit(folder, job, meta, envs, anchors, old):
    begin = time.perf_counter()
    spec = dict(tasks())[job]
    net = Controlled(spec, meta["scale"])
    law, batch = envs["ordinary"]
    stats = net.calibrate(anchors, batch, law.w, spec)
    opt = torch.optim.Adam(net.parameters(), lr=.003, foreach=False)
    saved, gradients = {}, []
    replay, paired = 0., None
    for step in range(49):
        opt.zero_grad(set_to_none=True)
        scores, gaps = history(net, envs, step < 48)
        value = sum(z["value"] for z in scores.values())/len(scores)
        if gaps:
            replay = max(replay, *gaps.values())
        if step in (0, 16, 48):
            saved[step] = dict(value=value, scores=scores)
        if step == 16 and spec[:2] == ("raw", "flat"):
            _, _, body, risk, seed = spec
            ref = old["models"][f"{body}_{risk}_ridge_{seed}"]["history"]["16"]["value"]
            paired = abs(ref-value)
            require(paired < 1.e-10, "original trajectory")
        if step == 48:
            break
        require(all(p.grad is not None for p in net.parameters()), "connected")
        gradients.append(float(torch.nn.utils.clip_grad_norm_(net.parameters(), 1.,
                                                              error_if_nonfinite=True)))
        opt.step()
    file = folder/(job+".pt")
    torch.save(net.state_dict(), file)
    row = dict(stats=stats, history=saved, seconds=time.perf_counter()-begin, replay=replay,
               dimensions=sum(p.numel() for p in net.parameters()), gradients=gradients, paired=paired,
               job=job, table=digest(file), sources=sources())
    dump(folder/(job+".json"), row)
    print(job, *(round(v["value"], 7) for v in saved.values()), round(row["seconds"], 2), flush=True)


def worker(root, index, count):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    old = json.loads(Path("joint-dates-freeze.json").read_bytes())
    require(check(root/"hx") == old["hx"] and old["sources"] == original(), "same experiment")
    meta = json.loads(Path("joint-dates-data.json").read_bytes())
    envs = {label: (Process(data), tensors(label, obs))
            for label, data, obs in training(root, meta)}
    folder = root/"condition"
    folder.mkdir(mode=0o700, exist_ok=True)
    anchors = intercepts(root)
    require(0 <= index < count, "worker")
    jobs = list(dict(tasks()))
    # Spread the different runtimes evenly across workers.
    for body in ("hx", "leak"):
        for job in [k for k in jobs if "_"+body+"_" in k][index::count]:
            fit(folder, job, meta, envs, anchors, old)


def freeze(root):
    folder = root/"condition"
    rows = {}
    for job, _ in tasks():
        row = json.loads((folder/(job+".json")).read_bytes())
        require(row.pop("sources") == sources() and row.pop("job") == job and
                digest(folder/(job+".pt")) == row["table"], "state")
        rows[job] = row
    require(len(rows) == 48 and all(r["dimensions"] == 4931 for r in rows.values()), "fits")
    dump(Path("condition-freeze.json"), dict(models=rows, sources=sources(), torch=torch.__version__,
                                              hx=check(root/"hx")))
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
