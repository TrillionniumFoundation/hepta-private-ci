"""Post hoc active-thread timing diagnostic. Keep the registered elapsed times unchanged."""
import argparse
import json
from pathlib import Path
from time import thread_time_ns
import numpy as np
from .engine import ROOT,SOURCE,Engine,panel,flatten,ARMS,sha,need,encode


def measure(source):
    engine = Engine()
    x,sizes,index = flatten(panel(source))
    report = json.loads((ROOT/"summary.json").read_bytes())
    values = np.empty(len(x),"<f8")
    args = x.ctypes.data,sizes.ctypes.data,len(sizes),len(x),values.ctypes.data
    updates = len(x)-len(sizes)
    records = {k:[] for k in ARMS}
    for r in range(19):
        for i in range(len(ARMS)):
            j = (i+r)%len(ARMS)
            key = ARMS[j]
            t = thread_time_ns()
            count = engine.fn(j,*args)
            time = thread_time_ns()-t
            need(count>0 and sha(values[index-1].clip(0,1).tobytes())==report["predictions"][key],
                 "forecast drift")
            if r:
                records[key].append(time/updates)
    out = {}
    for name,values in records.items():
        out[name] = dict(zip(("q25","median","q75"),np.quantile(values,[.25,.5,.75]).tolist(),strict=True))
    return out


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source",default=SOURCE,type=Path)
    print(encode(measure(p.parse_args().source)).decode(),end="")
