"""Independent equivalence checks and matched timings on legal numerical events."""
from hashlib import sha256
from statistics import median
import argparse
import json
import sys
from pathlib import Path
from time import perf_counter_ns

import numpy as np

from . import physical_actions as a
from . import action_extract as ax
from .scale_visit_dense import dense_history
from .scale_replay import require
from .scale_visit import SCALES
import hia_action

HERE=Path(__file__).resolve().parent


def sample(n=4096):
    rng=np.random.default_rng(381805)
    for i,role in enumerate(a.ROLES):
        d=14 if role=="android" else 18
        mx=a.NORMS[i,:d].astype(int)
        hi=np.where(a.MATRIX[i,:d]>0,mx,0)
        lo=np.where(a.MATRIX[i,:d]<0,mx,0)
        events=rng.integers(0,mx+1,size=(n,d))
        yield role,np.vstack((events,mx,mx*0,lo,hi)).tolist()


def test_fields():
    out={}
    for scale in SCALES:
        model=ax.open_model(scale)
        stats={}
        for i,(role,events) in enumerate(sample()):
            y,err=model.predict(role,events)
            expected=np.asarray(events)@a.MATRIX[i,:len(events[0])].astype(int)
            require(np.array_equal(y,expected),"output mismatch")
            stats[role]=dict(n=len(events),digest=sha256(y.astype("<i8")).hexdigest(),
                            worst=float(max(err)),mismatch=int(np.sum(y!=expected)))
        out[scale]=stats
    return out


def bench(folder):
    scale="0.1B"
    report=json.loads((HERE/"scale_results.json").read_bytes())
    w,heads,c,_=a.build(folder,report,scale)
    compact=ax.open_model(scale)
    blocks={"dense":[],"compact":[],"direct":[]}
    per={}
    for i,(role,samples) in enumerate(sample(64)):
        weights=a.MATRIX[i,:len(samples[0])].astype(int).tolist()
        threshold=190 if role=="android" else 100
        for n in [1,4,16]:
            rows=samples[:n]
            def dense():
                x=np.stack([a.event(role,f) for f in rows])
                h=dense_history(w,c,x[:,None])[:,0]
                scores,_=a.decode(h@heads[i])
                return hia_action.choose([[int(v)] for v in scores],[1],threshold,1)
            def short():
                scores,_=compact.predict(role,rows)
                return hia_action.choose([[int(v)] for v in scores],[1],threshold,1)
            def direct():
                return hia_action.choose(rows,weights,threshold,1)
            methods=[("dense",dense),("compact",short),("direct",direct)]
            target=direct()
            ins=[]
            for j in range(4):
                times={}
                for label,fn in methods[j%3:]+methods[:j%3]:
                    t=perf_counter_ns()
                    pred=fn()
                    times[label]=perf_counter_ns()-t
                    require(pred==target,"different ranking")
                    if j:
                        blocks[label].append(times[label])
                if j:
                    ins.append(times)
            per[role+"_"+str(n)]=ins
    return dict(median_ms={k:median(v)/1e6 for k,v in blocks.items()},calls_per_arm=len(blocks['dense']),
                ns=per,calibration="1 discarded, 3 measured with rotated order")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("weights",type=Path)
    args=parser.parse_args()
    print(json.dumps(dict(check=test_fields(),timing=bench(args.weights),
                          numpy=np.__version__,python=sys.version.split()[0]),indent=2,allow_nan=False))
