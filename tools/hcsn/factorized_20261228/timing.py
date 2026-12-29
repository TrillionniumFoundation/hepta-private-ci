"""Matched ACT latency retaining all seven heads and using the installed first drive."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from .engine import prepare, need, RESEARCH
from ..renewal_evidence_20261228.runtime import Reader
from ..value_review_20261228.latency import (Dense, Small, SIZES, configuration, feedback,
                                            load, measure)
from ..value_review_20261228.account import dist

OLD = RESEARCH/"hcsn_value_review_20261228/timing"
DEST = RESEARCH/"hcsn_factorized_20261228"


def run_models(models,factors,size):
    with Reader(models/size) as model:
        return prepare(size,model,factors)


def profile(model, data, old):
    n = old["streams"]
    outcomes,fees,allowed,choices = data
    dense,compact = Dense(model),Small()
    observed = np.zeros((n,4),dtype="<f4")
    obs_hash = sha256()
    times = {"structured":[],"compact":[]}
    warm = {}
    changes = []
    for t in range(48):
        charge,legal = fees[:n,t].copy(),allowed[:n,t].copy()
        if not t:
            for name,agent in (("compact",Small()),("structured",Dense(model))):
                _,warm[name] = measure(agent.decide,observed,charge,legal)
        for a in (observed,charge,legal):
            obs_hash.update(a.tobytes())
        order = [("structured",dense),("compact",compact)]
        if t%2:
            order.reverse()
        for name,agent in order:
            prediction,elapsed = measure(agent.decide,observed,charge,legal)
            times[name].append(elapsed)
            if name=="structured":
                changes.extend([[t,int(i)] for i in np.flatnonzero(prediction!=choices[0,:n,t])])
        observed = feedback(choices[0,:n,t],outcomes[:n,t])
    need(obs_hash.hexdigest()==old["common_observation_sha256"], "input replay")
    need(len(dense.state)==model.cfg.layers,"incomplete state")
    return dict(streams=n, observation_sha256=obs_hash.hexdigest(),
                warm_ns=warm, decision_ns=times, changed_actions_time_world=changes)


def run(models, factors, trials, size):
    env = configuration()
    need(env["affinity_count"]==1,"need one pinned logical CPU")
    prev = (OLD/(size+".json")).read_bytes()
    original = json.loads(prev)
    parent,data = load(trials,size)
    model,elapsed = measure(run_models,models,factors,size)
    need(parent==model.parent==original["parent"],"identity")
    return dict(size=size, parent=parent, profile=model.identity, environment=env,
                reference_sha256=sha256(prev).hexdigest(), initialization_ns=elapsed,
                numeric_array_bytes=model.fields_only_bytes(), units=["wall_ns","cpu_ns"],
                trials=[profile(model,data,o) for o in original["profiles"]])


def summarize(folder):
    totals = {}
    for s in SIZES:
        f = json.loads((folder/(s+".json")).read_bytes())
        prev = (OLD/(s+".json")).read_bytes()
        need(sha256(prev).hexdigest()==f["reference_sha256"],"timing identity")
        old = json.loads(prev)
        need(f["size"]==s and old["parent"]==f["parent"] and
             len(f["trials"])==len(old["profiles"])==2,"profile mismatch")
        rows = []
        for a,b in zip(f["trials"],old["profiles"]):
            n = a["streams"]
            need(n==b["streams"] and a["observation_sha256"]==b["common_observation_sha256"],
                 "prefix mismatch")
            w = {k:dist(v) for k,v in a["decision_ns"].items()}
            w["prior_dense"] = dist(b["decision_ns"]["dense"])
            increase = (w["structured"]["mean"]-w["compact"]["mean"])/(1000*n)
            rows.append(dict(streams=n, wall_ms=w, different=len(a["changed_actions_time_world"]),
                             added_seconds_per_action_vs_compact=increase,
                             previous_dense_ratio=w["prior_dense"]["mean"]/w["structured"]["mean"],
                             same_run_compact_ratio=w["structured"]["mean"]/w["compact"]["mean"]))
        totals[s] = dict(numeric_array_bytes=f["numeric_array_bytes"], init_ms=f["initialization_ns"][0]/1.e6,
                         prior_payload=old["weight_bytes"], measurements=rows)
    return totals


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd",required=True)
    new = sub.add_parser("run")
    for name in ("models","factors","trials","output"):
        new.add_argument(name,type=Path)
    new.add_argument("size",choices=SIZES)
    summary = sub.add_parser("summary")
    summary.add_argument("folder",type=Path)
    summary.add_argument("--check",action="store_true")
    a = p.parse_args()
    if a.cmd=="run":
        out = run(a.models,a.factors,a.trials,a.size)
        a.output.mkdir(parents=True,exist_ok=True)
        with (a.output/(a.size+".json")).open("x") as z:
            z.write(json.dumps(out,indent=1,allow_nan=False)+"\n")
        print(a.size,"timed",flush=True)
    else:
        data = json.dumps(summarize(a.folder),indent=1,allow_nan=False)+"\n"
        if a.check:
            need(data==(DEST/"timing.json").read_text(),"timing summary differs")
            print("Matched timing summary")
        else:
            print(data,end="")
