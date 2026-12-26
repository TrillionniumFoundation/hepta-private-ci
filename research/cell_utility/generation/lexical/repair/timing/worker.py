"""Resident endpoint. One command produces exactly one independent training run."""
from pathlib import Path
import struct
import sys
from time import perf_counter_ns as wall,process_time_ns as cpu

import numpy as np
import torch

from ....data import require
from .. import fit,simulator as sim
from ..context.explore import setup,sweep,LAYOUTS as RULE
from .methods import train,METHODS,LAYOUTS

READY = struct.Struct("<QQ")
TIMING = struct.Struct("<QQQQQ")


def warmup():
    x = np.random.default_rng(113).integers(0,2,size=(41,8)).astype(bool)
    y = np.array([fit.hand(row) for row in x])
    for method in METHODS:
        train(method,x,y)


def run(lib,records,orders,key,method):
    t0,w0 = cpu(),wall()
    users = [sim.Local(lib,r) for r in records]
    x = np.array([user.read() for user in users],bool)
    shots = writes = 0

    def feedback(i,m):
        nonlocal shots,writes
        trial = users[i].copy()
        for j in fit.SUBSETS[m]:
            trial.request(j)
            writes += 1
        shots += 1
        return trial.available()

    history = sweep(x,feedback,orders[key[-1]],key.startswith("A"))
    require((shots,writes)==(41*24,41*37),"real paid interventions")
    labels = history[24][0]
    t1,w1 = cpu(),wall()
    payload = train(method,x,labels)
    t2,w2 = cpu(),wall()
    return payload,TIMING.pack(t2-t0,w2-w0,t2-t1,w2-w1,t1-t0)


def serve(repo,side,reader,writer):
    torch.set_num_threads(1)
    t0 = cpu()
    roster,reports = fit.sources(repo)
    groups,orders = setup(0,reports)
    training = sim.inventory(repo,roster)[0]["train"]
    records = [training[i] for i in groups[side]]
    require(len(records)==41,"endpoint tasks")
    lib = sim.classes(repo)
    t1 = cpu()
    warmup()
    writer.write(READY.pack(t1-t0,cpu()-t1))
    writer.flush()
    while True:
        command = reader.read(1)
        if not command:
            return
        code = command[0]
        require(code<len(METHODS)*len(LAYOUTS),"unknown experiment")
        layout = LAYOUTS[code//len(METHODS)]
        method = METHODS[code%len(METHODS)]
        payload,profile = run(lib,records,orders,RULE[layout][side],method)
        writer.write(payload+profile)
        writer.flush()


if __name__=="__main__":
    require(len(sys.argv)==3 and sys.argv[2] in ("0","1") and not sys.stdin.isatty()
            and not sys.stdout.isatty(),"internal command channel")
    serve(Path(sys.argv[1]),int(sys.argv[2]),sys.stdin.buffer,sys.stdout.buffer)
