from pathlib import Path
import os
import json
import numpy as np
from threadpoolctl import threadpool_info
from .events import prepare,identity,active
from .archive import need,split
from .model import design,SEEDS,clock
from .accelerate import accelerated
from .majorize_run import examine
from .fit import save


def run(root):
    need(all(t["num_threads"]==1 for t in threadpool_info()),"single thread")
    folder = root/"train"
    a,classes,_ = prepare(split("train"))
    lock = json.loads((folder/"lock.json").read_bytes())
    need(identity(a["x"],a["y"],a["hashes"],a["sizes"])==lock["input"],"train")
    x,y,groups,_ = active(a,list(range(8)),len(classes))
    test,_,_ = prepare(split("test"),classes)
    old = json.loads((root/"test.json").read_bytes())
    need(identity(test["x"],test["y"],test["hashes"],test["sizes"])==old["holdout"],"test")
    prior = json.loads((root/"majorize.json").read_bytes())
    trials = {}
    times = {}
    with np.load(folder/"models.local.npz",allow_pickle=False) as z:
        for seed in SEEDS:
            name = "joint8_"+str(seed)
            b,w = z[name+"_0"],z[name+"_1"]
            need(identity(b,w)==lock["trained"][name]["digest"],"identity")
            h,prep = clock(design,x,b,True)
            times[seed] = dict(hidden_ns=prep)
            pair = {}
            panel = {}
            for short in ([True,False] if seed==83 else [False,True]):
                models,cost,ns = accelerated(h,y,groups,short)
                key = "packed" if short else "full"
                times[seed][key] = ns
                pair[key] = models
                checks = {n:dict(w=identity(m),metrics=examine(test,b,m)) for n,m in models.items()}
                panel[key] = dict(cost=cost,scores=checks)
                print(seed,key,[v["metrics"]["free"]["complete"] for v in checks.values()],flush=True)
            need(panel["full"]["scores"][1]["w"]==prior[name]["stages"]["1"]["digest"],"initial move")
            stats = {}
            for i,m in pair["full"].items():
                v = pair["packed"][i]
                first = panel["full"]["scores"][i]["metrics"]
                last = panel["packed"]["scores"][i]["metrics"]
                stats[i] = dict(error=float(abs(m-v).max()),
                                changed=int(((h@m).argmax(1)!=(h@v).argmax(1)).sum()),
                                own=first["free"]==last["free"],teacher=first["forced"]==last["forced"])
            r = prior[name]
            current = panel["full"]["scores"][16]["metrics"]["free"]
            base = r["stages"]["64"]["score"]["free"]
            gates = dict(lower=panel["full"]["cost"]["updates"][16][1]<r["solver"]["loss"][-1],
                         complete=current["complete"]>=base["complete"],
                         hits=current["hits"]>=base["hits"],false=current["false_call"]<=base["false_call"])
            trials[seed] = dict(comparison=stats,gates=gates,**panel)
            del h
    save(root,"accelerate.json",trials)
    save(root,"accelerate_ns.json",times)


if __name__=="__main__":
    run(Path(os.environ["ARUN"]))
