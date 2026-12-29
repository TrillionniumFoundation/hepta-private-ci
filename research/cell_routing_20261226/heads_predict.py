"""Produce secondary streams in private, one language at a time, per seed."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from chapter_replication import ARMS,SEEDS,HERE,check,save,digest,setup,windows
from chapter_score import predict,load_arm,vector_id
from chapter_counts import Bank
from prefix_experiment import TRAIN,EXPERTS
from mixture_extra import STREAMS
from heads_panel import PLAN,decode

PANEL = "21036ee9283e66a98470373e1908b687cf05e37878321521e956913439d8347e"


def inputs(groups):
    path = groups/"heads_panel.json"
    check(digest(path)==PANEL,"panel")
    data = json.loads(path.read_bytes())
    check(data["plan"]==PLAN and data["source"]==digest(HERE/"heads_panel.py") and
          len(data["languages"])==43 and data["counts"][-1]["n"]==2100,"coverage")
    return data


def extra(seed,repo,book,trained,groups,prior,out):
    check(seed in SEEDS,"seed")
    data = inputs(groups)
    train = trained/"chapter_train.json"
    check(digest(train)==TRAIN and digest(prior)==STREAMS,"training")
    chapters,_,classes = setup(repo,book)
    cases = {v["name"]:v for v in json.loads(train.read_bytes())["rows"] if v["seed"]==seed}
    nets = [load_arm(classes,trained,cases[k]) for k in ARMS]
    bank = Bank()
    bank.train(windows(chapters,seed))
    out.mkdir(mode=0o700,exist_ok=True)
    rows = []
    for locale in data["languages"]:
        key = "test_"+locale
        source = data["groups"][key]
        docs = decode(groups/(key+".bin"),source)
        name = str(seed)+"_"+key+".npz"
        dst = out/name
        receipt = out/(name+".json")
        if receipt.exists():
            saved = json.loads(receipt.read_bytes())
            check(saved["file"]==name and saved["seed"]==seed and saved["key"]==key and
                  digest(dst)==saved["sha"] and saved["script"]==digest(Path(__file__)) and
                  saved["panel"]==PANEL,"prior entry")
            rows.append(saved)
            continue
        start = perf_counter_ns()
        q = np.asarray([v for s in docs for v in bank.scores(s)],dtype="<f8")
        times = [perf_counter_ns()-start]
        values = [q]
        for model in nets:
            begin = perf_counter_ns()
            values.append(predict(model,docs,False))
            times.append(perf_counter_ns()-begin)
        p = np.column_stack(values)
        lens = np.asarray([len(x)-1 for x in docs],dtype="<u8")
        check(np.all((p>0)&(p<=1)) and p.shape==(source["targets"],7) and
              int(lens.sum())==len(p),"predictions")
        temp = out/(name+".partial.npz")
        np.savez(temp,p=p,lens=lens)
        temp.replace(dst)
        row = dict(seed=seed,key=key,file=name,sha=digest(dst),values=vector_id(p),
                   targets=len(p),ns=times,panel=PANEL,script=digest(Path(__file__)))
        save(receipt,row)
        rows.append(row)
        print(seed,len(rows),locale,len(p),round(sum(times)/1.e9,3),flush=True)
    save(out/("heads_"+str(seed)+".json"),dict(plan=PLAN,train=TRAIN,panel=PANEL,
         experts=EXPERTS,script=digest(Path(__file__)),seed=seed,rows=rows))


if __name__=="__main__":
    extra(int(sys.argv[1]),*(Path(p).resolve() for p in sys.argv[2:]))
