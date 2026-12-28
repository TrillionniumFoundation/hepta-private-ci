"""Budget-preserving offline interventions. No selection on B or test."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys
from time import perf_counter

import numpy as np

from ...corpus import load
from ...fit import stamp
from ...model import check
from ..fit import EPOCHS, GRAPH, SEEDS, learned_rate, one, signatures as previous_signatures
from ..model import VOTE_BYTES
from ..scoring import unpack
from .controller import KINDS,center,relocate,supervised


HERE = Path(__file__).parent


def signatures():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in ("PLAN.md","controller.py","fit.py")}


def prior(previous):
    frozen = json.loads((HERE.parent/"frozen.json").read_text())
    check(frozen["program"]==previous_signatures(),"changed prior program")
    with np.load(Path(previous)/"models.npz",allow_pickle=False) as saved:
        states = {k:saved[k] for k in saved.files}
    check(stamp(states)==frozen["stamp"],"changed prior checkpoint")
    return frozen,states


def choices(kind):
    return (*GRAPH,"mlp") if kind=="center" else GRAPH


def train(repo,previous,folder):
    locked,old = prior(previous)
    start = perf_counter()
    data = load(repo,"train")
    times = dict(read=perf_counter()-start)
    check(np.array_equal(data.histories,old["histories"]) and data.meta==locked["training"],"corpus")
    a,b = data.rows(0),data.rows(1)
    states = dict(histories=data.histories)
    logs = {}
    for seed in SEEDS:
        saved = locked["fits"][str(seed)]
        ref = unpack(old,f"{seed}_gate",saved["controller"])
        t = perf_counter()
        new = supervised(data,a,seed)
        times[f"{seed}_supervised"] = perf_counter()-t
        reports = {}
        for kind,base in zip(KINDS,(ref,relocate(ref),new),strict=True):
            tag = f"{seed}_{kind}"
            gate,info = center(data,a,base)
            rate = learned_rate(data,a,gate)
            info.update(rate=rate,verification_bytes=len(a)*2*VOTE_BYTES,
                        supervised_bytes=len(a)*2*VOTE_BYTES*EPOCHS if kind=="logistic" else 0,
                        gate=stamp(gate))
            states.update({tag+"_gate_"+k:v for k,v in gate.items()})
            logs_arm = {}
            for arm in choices(kind):
                start = perf_counter()
                model,record = one(seed,data,b,arm,gate,rate)
                name = tag+"_"+arm
                times[name] = perf_counter()-start
                check(stamp(gate)==info["gate"],"gate changed")
                before = saved["refits"][arm]
                check(all(record[k]==before[k] for k in ("order","initial","forward_payload","trainable")),
                      "paired reset")
                logs_arm[arm] = record
                states.update({name+"_"+k:v for k,v in model.items()})
            reports[kind] = dict(recenter=info,arms=logs_arm)
            print(tag,round(rate,5),file=sys.stderr,flush=True)
        logs[str(seed)] = reports
    folder = Path(folder)
    folder.mkdir(exist_ok=True,parents=True)
    np.savez(folder/"models.npz",**states)
    times["peak_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (folder/"train.json").write_text(json.dumps(times,sort_keys=True,indent=1))
    return dict(previous=locked["stamp"],corpus=data.meta,logs=logs,program=signatures(),stamp=stamp(states))


if __name__=="__main__":
    print(json.dumps(train(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
