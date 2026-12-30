"""Within-step physical evaluations in isolated local Chromium. No score memoization."""
import argparse
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter_ns

import numpy as np

from . import physical_actions as core
from .scale_visit_dense import dense_history
import hia_action
import lab
from policy import CELLS

SEEDS=tuple(range(72090,72096))


@contextmanager
def use_physical(weights,heads,config,receipt):
    original=hia_action.choose
    names={tuple(v.w):k for k,v in CELLS.items()}
    def act(rows,coeff,threshold,margin):
        role=names[tuple(coeff)]
        select=core.ROLES.index(role)
        start=perf_counter_ns()
        events=np.stack([core.event(role,x) for x in rows])
        hidden=dense_history(weights,config,events[:,None])[:,0]
        scores,err=core.decode(hidden@heads[select])
        choice,values=original([[int(s)] for s in scores],[1],threshold,margin)
        elapsed=perf_counter_ns()-start
        receipt.append([role,len(rows),choice,max(map(float,err)),elapsed])
        return choice,values
    hia_action.choose=act
    try:
        yield
    finally:
        hia_action.choose=original


def main(folder,out):
    lab.validate_files()
    w,heads,c,info=core.build(folder,json.loads((core.HERE/"scale_results.json").read_bytes()),"0.1B")
    kernel=lab.ThetaMemory(backend="hia")
    digest=sha256()
    summary={}
    controls={}
    with lab.sync_playwright() as p,out.open("x") as stream:
        browser=lab.new_browser(p)
        for mode in ("base_mouse","physical_mouse","physical_touch"):
            touch=mode.endswith("touch")
            page=lab.new_page(browser,touch)
            counts=Counter()
            timings=[]
            maxerr=0.
            roles=Counter()
            for task in lab.TASKS:
                for seed in SEEDS:
                    receipts=[]
                    if mode=="base_mouse":
                        r=lab.episode(page,task,seed,"full",touch,kernel)
                        controls[task,seed]=r
                    else:
                        with use_physical(w,heads,c,receipts):
                            r=lab.episode(page,task,seed,"full",touch,kernel)
                        if len(receipts)!=r["vm"]:
                            raise ValueError("missing physical event")
                        for role,n,ix,err,ns in receipts:
                            roles[role]+=1
                            counts["candidates"]+=n
                            maxerr=max(maxerr,err)
                            timings.append(ns)
                        counts["matched_control_path"]+=int(r["steps"]==controls[task,seed]["steps"])
                    counts["ok"]+=int(r["ok"])
                    counts["tasks"]+=1
                    counts["vm"]+=r["vm"]
                    row=json.dumps([mode,r,receipts],separators=(",",":"),allow_nan=False)+"\n"
                    digest.update(row.encode())
                    stream.write(row)
                    stream.flush()
            summary[mode]=dict(counts=counts,roles=roles,max_decode_error=maxerr,
                               median_compute_ms=float(np.median(timings))/1e6 if timings else None)
            page.context.close()
        version=browser.version
        browser.close()
    return dict(sha256=digest.hexdigest(),trunk=info["template_sha256"],seeds=SEEDS,
                chromium=version,summary=summary,external_actions=0,
                harness_sha256=sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("weights",type=Path)
    parser.add_argument("log",type=Path)
    args=parser.parse_args()
    print(json.dumps(main(args.weights,args.log),indent=2))
