"""Bootstrap task seeds in pairs. Timings are paired by task, not by character."""
from math import fsum
from pathlib import Path
import json
import sys
import numpy as np

from block_confirm import METRICS,summarize
from massive_panel import body,require

HERE=Path(__file__).resolve().parent


def contrast(doc,other,draws):
    rows=doc["records"]
    require(summarize(rows,doc["name"])==doc,"recount")
    require(all("failed" not in r[k] for r in rows for k in ("edit",other)),"pair")
    results={}
    for name in (*METRICS,"ratio"):
        if name=="shrunk" and other!="bp":
            continue
        if name=="ratio":
            if other=="backoff":
                continue
            delta=np.array([r["edit"]["ns"]/r[other]["ns"] for r in rows])
            estimate=np.median
        else:
            factor=dict(hits=16,exact=16,symbols=256).get(name,1)
            delta=np.array([(r["edit"][name]-r[other][name])/factor for r in rows])
            estimate=np.mean
        boot=estimate(delta[draws],axis=1)
        ci=np.quantile(boot,[.025,.975],method="linear")
        results[name]=dict(point=float(estimate(delta)),interval=ci.tolist(),
                           smaller=int((delta<(1 if name=="ratio" else 0)).sum()),
                           ties=int((delta==(1 if name=="ratio" else 0)).sum()))
    return results


def report():
    # Reuse each resample for both labels to preserve the shared random stream.
    draws=np.random.Generator(np.random.PCG64(52827901)).integers(128,size=(10000,128))
    output={}
    for name in ("cp","random"):
        doc=json.loads((HERE/f"confirm_{name}.json").read_bytes())
        output[name]={k:contrast(doc,k,draws) for k in ("bp","old","backoff")}
    return output


if __name__=="__main__":
    sys.stdout.buffer.write(body(report())+b"\n")
