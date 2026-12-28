"""Warm alternating-order comparison on unchanged held-out words."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

from massive_panel import body,digest,require
from utf8_route_live import evaluate as full_score
from utf8_switch_live import MAIN,evaluate
from utf8_switch_trial import models


def bench(lib,a,b,old,folder,source):
    cells,network,panels=models(lib,a,b,old,folder)
    raw=(source/"utf8_switch_trial.json").read_bytes()
    report=json.loads(raw)
    def read(w):
        x=evaluate(cells,w,network,MAIN)
        return x.switched,x.visits
    def full(w):
        loss,_,n=full_score(cells,w,False)
        return loss,n
    result={}
    for part,(ids,words,flags,classes) in panels.items():
        doc=report["panels"][part]
        saved=(source/(part+".switch")).read_bytes()
        require(sha256(saved).hexdigest()==doc["rows"] and digest(words)==doc["phrases"]
                and digest(ids)==doc["ids"],"alignment")
        keep,rows=json.loads(saved)
        require(keep==flags and len(words)==len(rows),"shape")
        predictions={"main":[tuple(r[2][0]) for r in rows],"full":[(r[1],r[0]*10) for r in rows]}
        for w in words[:25]:
            full(w)
            read(w)
        times={"main":[],"full":[]}
        methods=[("main",read),("full",full)]
        for i in range(4):
            for name,func in methods[::(-1 if i%2 else 1)]:
                start=perf_counter_ns()
                scores=[func(w) for w in words]
                times[name].append(perf_counter_ns()-start)
                require(scores==predictions[name],"live outputs")
            print(part,i,flush=True,file=sys.stderr)
        result[part]=dict(elapsed_ns=times,speed=median(times["full"])/median(times["main"]),
                          visits={k:sum(n for _,n in v) for k,v in predictions.items()})
    return dict(run=sha256(raw).hexdigest(),groups=result)


if __name__=="__main__":
    sys.stdout.buffer.write(body(bench(*map(Path,sys.argv[1:])))+b"\n")
