"""Directly re-run the six browser heads using only extracted numerical fields."""
from collections import Counter
from contextlib import contextmanager
import json
from statistics import median
from time import perf_counter_ns
from hashlib import sha256
from pathlib import Path

from . import action_extract as ax
from .scale_replay import require
from .live_physical import SEEDS
import hia_action
import lab
from policy import CELLS

HERE=Path(__file__).resolve().parent


@contextmanager
def reader(model):
    names={tuple(v.w):k for k,v in CELLS.items()}
    original=hia_action.choose
    receipts=[]
    def select(rows,w,threshold,margin):
        role=names[tuple(w)]
        t=perf_counter_ns()
        s,err=model.predict(role,rows)
        ix,vals=original([[int(v)] for v in s],[1],threshold,margin)
        receipts.append((role,len(rows),ix,float(max(err)),perf_counter_ns()-t))
        return ix,vals
    hia_action.choose=select
    try:
        yield receipts
    finally:
        hia_action.choose=original


def run():
    model=ax.open_model("0.1B")
    lab.validate_files()
    kernel=lab.ThetaMemory(backend="hia")
    summary={}
    with lab.sync_playwright() as p:
        browser=lab.new_browser(p)
        for touch in (False,True):
            page=lab.new_page(browser,touch)
            log=[]
            times=[]
            err=0.
            totals=Counter()
            with reader(model) as rec:
                for task in lab.TASKS:
                    for seed in SEEDS:
                        rec.clear()
                        row=lab.episode(page,task,seed,"full",touch,kernel)
                        require(len(rec)==row["vm"],"missing proposal")
                        log.append(row)
                        totals["steps"]+=len(rec)
                        totals["ok"]+=int(row["ok"])
                        for role,n,ix,e,clock in rec:
                            totals["candidates"]+=n
                            times.append(clock)
                            err=max(err,e)
            page.context.close()
            # No frozen actions or target read until the whole arm completes.
            raw=(HERE/("live_group_%d.jsonl"%(2 if touch else 1))).read_bytes()
            reference=[json.loads(x)[1] for x in raw.splitlines()]
            require(len(reference)==len(log)==138,"arm length")
            mismatches=[[r["task"],r["seed"]] for r,old in zip(log,reference,strict=True) if r!=old]
            summary["touch" if touch else "mouse"]=dict(
                tasks=len(log),**totals,mismatches=mismatches,reference_sha256=sha256(raw).hexdigest(),
                outcome_sha256=sha256(json.dumps(log,sort_keys=True).encode()).hexdigest(),
                median_ms=median(times)/1e6,max_error=err)
        version=browser.version
        browser.close()
    return dict(chromium=version,summary=summary,read_dense_checkpoint=False)


if __name__=="__main__":
    print(json.dumps(run(),indent=2,allow_nan=False))
