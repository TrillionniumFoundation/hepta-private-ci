"""Full-population adjoints under a common small-signal gain and exact prior trajectory controls."""
import argparse
import json
import os
from pathlib import Path
import time

import torch
from av_data import digest, dump
from condition import intercepts
from condition_eval import load as previous
from condition_fit import sources as shared
from dates_opt import Process
from joint_dates import tensors
from joint_dates_data import training
from joint_dates_fit import history
from resource_opt import require
from roll_bank import Reissue, pinned, tasks


def sources():
    return {**shared(), **{k: digest(k) for k in (
        "ROLL_BANK.md", "roll_fit.py", "roll_bank.py", "condition_fit.py", "condition-freeze.json",
        "condition_eval.py", "roll-derivative.json")}}


def fit(root, name, spec, envs, scale, anchors, old):
    folder = root/"roll"
    file = folder/(name+".pt")
    path = file.with_suffix(".json")
    if path.exists():
        row = json.loads(path.read_bytes())
        require(row["sources"] == sources() and row["table"] == digest(file)
                and row["pinned"] == pinned() and row["name"] == name, "checkpoint")
        return
    started = time.perf_counter()
    net = Reissue(spec, scale)
    law, inputs = envs["ordinary"]
    stats = net.calibrate(anchors, inputs, law.w)
    opt = torch.optim.Adam(net.parameters(), lr=.003, foreach=False)
    saved, norms, error = {}, [], 0.
    for step in range(49):
        opt.zero_grad(set_to_none=True)
        scores, gaps = history(net, envs, step < 48)
        if gaps:
            error = max(error, *gaps.values())
        if step in (0, 16, 48):
            saved[str(step)] = dict(value=sum(z["value"] for z in scores.values())/len(scores),
                                    scores=scores)
        if step == 48:
            break
        require(all(v.grad is not None for v in net.parameters()), "connected")
        norms.append(float(torch.nn.utils.clip_grad_norm_(net.parameters(), 1., error_if_nonfinite=True)))
        opt.step()
    control = None
    if spec[0] == "leak":
        key = "scaled_table_"+name
        ref = previous(root, old, key, ("scaled", "table", *spec), scale)
        diff = max(float(abs(v-ref.state_dict()[k]).max()) for k, v in net.state_dict().items())
        control = max(diff, *(abs(old["models"][key]["history"][t]["value"]-z["value"])
                              for t, z in saved.items()))
        require(control < 1.e-10, "paired trajectory and weights")
    torch.save(net.state_dict(), file)
    row = dict(history=saved, stats=stats, gradients=norms, replay=error, control=control,
               dimensions=sum(v.numel() for v in net.parameters()), seconds=time.perf_counter()-started,
               name=name, sources=sources(), table=digest(file), pinned=pinned())
    dump(path, row)
    print(name, *(round(z["value"], 7) for z in saved.values()), "%.2f" % row["seconds"], flush=True)


def main(root, worker):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    old = json.loads(Path("condition-freeze.json").read_bytes())
    ready = json.loads(Path("roll-derivative.json").read_bytes())
    require(old["sources"] == shared() and ready["pinned"] == pinned()
            and all(digest(k) == v for k, v in ready["sources"].items()), "prior conditions")
    meta = json.loads(Path("joint-dates-data.json").read_bytes())
    folder = root/"roll"
    folder.mkdir(mode=0o700, exist_ok=True)
    if worker:
        first, count = worker
        require(0 <= first < count, "worker")
        envs = {label: (Process(data), tensors(label, obs))
                for label, data, obs in training(root, meta)}
        anchors = intercepts(root)
        for name, spec in list(tasks())[first::count]:
            fit(root, name, spec, envs, meta["scale"], anchors, old)
    else:
        rows = {}
        for name, spec in tasks():
            row = json.loads((folder/(name+".json")).read_bytes())
            require(row.pop("sources") == sources() and row.pop("pinned") == pinned()
                    and row.pop("name") == name and row["table"] == digest(folder/(name+".pt"))
                    and row["dimensions"] == 4931, "parameter identity")
            rows[name] = row
        dump(Path("roll-freeze.json"), dict(models=rows, sources=sources(), pinned=pinned(),
                                             torch=torch.__version__))
        print(len(rows), max(r["replay"] for r in rows.values()))


if __name__ == "__main__":
    os.umask(0o077)
    ap = argparse.ArgumentParser()
    ap.add_argument("--worker", nargs=2, type=int)
    main(Path(os.environ["AV_CACHE"]), ap.parse_args().worker)
