"""Price selection clocks for locked training panels only, never user text."""
from hashlib import sha256
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
import os
import numpy as np
from .archive import need
from .events import identity
from .fit import save
from .matched import ARMS
from .price_curves import lock,MATCHED
from .price import Panel,build,encode,now,B
from .test_price import verify


def match(x,y,counts,record):
    e,p,n = counts
    need(e==8034 and p+n==53093 and 0<p and 0<n,"training population")
    need(identity(x,y)==record["curve"] and len(x)==record["n"] and
         y.shape==(len(x),4) and x[0]==-np.inf and np.isfinite(x[1:]).all() and
         np.all(x[1:]>x[:-1]),"panel")
    allowed = np.flatnonzero(y[:,2]*10<=n)
    need(len(allowed)==record["ok"],"candidates")
    i = int(allowed[np.lexsort((allowed,y[allowed,2],-y[allowed,1],-y[allowed,0]))[0]])
    need(float(x[i]).hex()==record["limit"] and y[i].tolist()==record["scores"],"target")
    a,h,f,_ = record["scores"]
    return 0,(i,(a*B+h)*B+n-f+1)


def inspect_curve(functions,counts,x,y,record):
    target = match(x,y,counts,record)
    order = ("hia","c","numpy")
    runs = []
    for trial in range(-1,9):
        begin = now()
        frame = encode(counts,y)
        encoded = now()
        panel = Panel(frame)
        prepared = now()
        shift = max(trial,0)%len(order)
        row = dict(pack=encoded-begin,guards_copy=prepared-encoded,calls=[])
        for name in order[shift:]+order[:shift]:
            begin = now()
            elapsed = panel.timed(functions.get(name),target)
            row["calls"].append([name,elapsed,now()-begin])
        # Pure reduction on trusted resident int64 columns. Diagnostic only.
        begin = now()
        a,h,f,_ = y.T
        score = ((a*B+h)*B+counts[-1]-f)+1
        score[10*f>counts[-1]] = 0
        i = int(score.argmax())
        key = int(score[i])
        row["numpy_trusted"] = now()-begin
        need((i,key)==target[1],"trusted selection")
        runs.append(row)
    def median_call(arm):
        return median(next(t for name,t,_ in r["calls"] if name==arm) for r in runs[1:])
    wins = all(median_call("hia")<median_call(o) for o in ("c","numpy"))
    result = dict(curve=record["curve"],bytes=len(frame),rows=len(x),wire=sha256(frame).hexdigest(),
                  index=target[1][0],score=target[1][1],limit=record["limit"],values=record["scores"],
                  hia_call_faster=wins)
    return result,runs


def run(root):
    prior = lock(root,"matched",MATCHED)
    with TemporaryDirectory() as d:
        fns,provenance,times = build(Path(d))
        checks = verify(fns)
        out = dict(pin=MATCHED,compiler=provenance,synthetic=checks,panels={})
        times["panels"] = {}
        with np.load(root/"curves.local.npz",allow_pickle=False) as data:
            counts = tuple(map(int,data["counts"]))
            out["population"] = counts
            for name in ARMS:
                row,runs = inspect_curve(fns,counts,data[name+"_x"],data[name+"_y"],
                                         prior["calibration"][name])
                out["panels"][name] = row
                times["panels"][name] = runs
                print(name,row["index"],row["hia_call_faster"],flush=True)
    save(root,"price_native.json",out)
    save(root,"price_native_ns.json",times)


if __name__=="__main__":
    run(Path(os.environ["ARUN"]))
