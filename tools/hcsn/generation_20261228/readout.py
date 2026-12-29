"""Read-only, one-world advisory entry point for the recorded offline policy heads."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

import numpy as np

from .actor import FullWidth
from .birth import BASE,digest,need,unpack
from .review import ROOT,PIN


def open_weights(folder,generation):
    need(type(generation) is int and 0<=generation<=4,"choose generation 0 through 4")
    results = (ROOT/"results.json").read_bytes()
    receipt = json.loads((ROOT/"recovered.json").read_bytes())
    need(receipt["records_sha256"]==digest(results),"results identity")
    records = json.loads(results)
    need(records["model"]==BASE and records["freeze_sha256"]==PIN,"scope")
    transitions = records["generations"]
    current = transitions[0]["ancestor"]
    for step,row in enumerate(transitions[:generation],1):
        need(step==row["generation"] and row["ancestor"]==current,"history")
        current = row["proposal"] if row["accepted"] else current
        need(current==row["committed"],"commit")
    data = (folder/f"committed_{generation}.f32").read_bytes()
    need(digest(data)==current,"wrong checkpoint")
    unpack(data)
    return data


def event(previous,request):
    need(type(request) is dict and set(request)=={"last","fee","allowed"},"event fields")
    fee,legal,last = (request[k] for k in ("fee","allowed","last"))
    need(type(fee) is list and len(fee)==4 and
         all(type(x) in (int,float) and .05<=x<=.6 for x in fee),"fee range")
    need(type(legal) is list and len(legal)==4 and all(type(x) is bool for x in legal),
         "boolean mask")
    obs = np.zeros((1,4),dtype="<f4")
    if previous:
        need(type(last) is int and last in (0,1),"outcome for previous selection")
        obs[0,previous-1] = 2*last-1
    else:
        need(last is None,"no previous action")
    return obs,np.array([fee]),np.array([legal],bool)


def advisory(policy,stream):
    previous = 0
    for t,line in enumerate(stream):
        need(t<48 and len(line)<=4096,"one short trajectory only")
        obs,fee,legal = event(previous,json.loads(line))
        act,ctrl = policy.score(obs,fee,legal)
        scores = np.where(legal[0],act[0],-np.inf)
        previous = int(np.argmax(np.r_[0.,scores]))
        yield dict(tick=t,suggestion=previous,ACT=act[0].tolist(),CTRL=ctrl[0].tolist())


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("models",type=Path)
    p.add_argument("weights",type=Path)
    p.add_argument("--generation",type=int,choices=range(5),required=True)
    args = p.parse_args()
    w = open_weights(args.weights,args.generation)
    with FullWidth(args.models/"0.1B") as model:
        model.initialize()
        model.install(w,False)
        for row in advisory(model,sys.stdin):
            print(json.dumps(dict(row,checkpoint=digest(w),generation=args.generation,
                                  offline_only=True),allow_nan=False),flush=True)


if __name__=="__main__":
    main()
