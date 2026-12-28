"""Deterministic full-population training for additional physical readouts."""
from pathlib import Path
import time
import json
import torch

from av_data import digest, dump
from condition import intercepts
from dates_opt import Process
from joint_dates import tensors
from joint_dates_data import training
from joint_dates_fit import history
from resource_opt import require


def learn(net, environments, anchors, updates=48):
    start = time.perf_counter()
    law, batch = environments["ordinary"]
    calibration = net.calibrate(anchors, batch, law.w)
    optim = torch.optim.Adam(net.parameters(), lr=.003, foreach=False)
    saved, norms = {}, []
    replay = 0.
    for step in range(updates+1):
        optim.zero_grad(set_to_none=True)
        scores, gaps = history(net, environments, step < updates)
        if gaps:
            replay = max(replay, *gaps.values())
        if step in (0, 16, updates):
            saved[str(step)] = dict(scores=scores, value=sum(r["value"] for r in scores.values())/len(scores))
        if step == updates:
            break
        require(all(p.grad is not None for p in net.parameters() if p.requires_grad), "whole graph")
        norms.append(float(torch.nn.utils.clip_grad_norm_(net.parameters(), 1., error_if_nonfinite=True)))
        optim.step()
    return dict(stats=calibration, gradients=norms, history=saved, replay=replay,
                dimensions=sum(p.numel() for p in net.parameters() if p.requires_grad),
                seconds=time.perf_counter()-start)


def run(root, folder, worker, jobs, make, bindings, params, updates=48):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    cfg = json.loads(Path("joint-dates-data.json").read_bytes())
    work = root/folder
    work.mkdir(mode=0o700, exist_ok=True)
    first, count = worker or (0, 1)
    require(0 <= first < count and jobs, "tasks")
    if worker:
        env = {tag: (Process(d), tensors(tag, batch)) for tag, d, batch in training(root, cfg)}
        anchors = intercepts(root)
    rows = {}
    for name, spec in list(jobs.items())[first::count]:
        file = work/(name+".pt")
        note = file.with_suffix(".json")
        if worker and not note.exists():
            model = make(spec, cfg["scale"])
            row = learn(model, env, anchors, updates)
            torch.save(model.state_dict(), file)
            dump(note, dict(model=row, bindings=bindings, name=name, table=digest(file)))
        item = json.loads(note.read_bytes())
        row = item["model"]
        require(item["bindings"] == bindings and item["name"] == name and item["table"] == digest(file)
                and row["dimensions"] == params(spec) and len(row["gradients"]) == updates, "fit")
        rows[name] = dict(**row, table=item["table"])
        if worker:
            print(name, round(row["history"][str(updates)]["value"], 7),
                  round(row["seconds"], 2), flush=True)
    if not worker:
        dump(Path(folder+"-freeze.json"), dict(models=rows, **bindings, torch=torch.__version__))
        print(len(rows), max(r["replay"] for r in rows.values()))
