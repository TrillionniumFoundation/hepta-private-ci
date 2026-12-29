"""Startup after Python imports, plus direct compact-archive event and address checks."""
import argparse
import json
from pathlib import Path

import numpy as np

from .archive import load,HERE
from .engine import PINS,digest,need
from .run import run
from ..value_review_20261228.latency import configuration,measure


def profile(source,bundle,size):
    times = []
    for _ in range(12):
        engine, elapsed = measure(load,source,size)
        times.append(elapsed)
    base = load(source,size,False)
    keys = np.arange(765)
    _,before,_ = base.probe(keys)
    _,after,_ = engine.probe(keys)
    archived = json.loads((HERE/"physical"/(size+".json")).read_bytes())
    need(not before.any() and digest(after)==archived["probes"]["reads_sha256"],"archived table")
    request = bundle/"session"/(size+"-request.json")
    event,t = measure(run,engine,request)
    need(event["next"]==24 and set(event["signals"])==set(engine.readouts),"event API")
    return dict(configuration=configuration(),size=size,profile=engine.identity,
                read_ns=times,units=["wall","cpu"],warm_mean_ms=float(np.mean(times[1:],axis=0)[0]/1.e6),
                event24_ns=t, margin_deferred=event["margin_deferred"],
                field_sha256=digest(after),base_blank=True)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("bundle",type=Path)
    a = p.parse_args()
    for s in PINS:
        print(json.dumps(profile(a.archive,a.bundle,s),allow_nan=False),flush=True)
