"""Lock the rows, output columns and dev gates before generating new prompt combinations."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
from statistics import median

from ..hull.replay import build
from ..joint.replay import inputs, scoring
from ..joint.bank import observe
from ..replay import check, save, snapshot, timed
from ..solve import need
from ..source import FILES, VERSIONS, load
from .solve import robust

ROOT = Path(__file__).parent
METHODS = ("interval","normalized","x1.5","x2","loose","bp")


def fit(net,data,targets,method):
    if method=="interval":
        return robust(net,data,targets)
    if method.startswith("x"):
        v,info = build(net,data,targets,"normalized")
        v[:,129:] *= float(method[1:])
        return v,info
    return build(net,data,targets,method)


def digest(bank):
    return sha256(bank.detach().numpy().astype("<f4").tobytes()).hexdigest()


def train(folder,repository):
    (net,tok,f,_,r),init = timed(lambda: load(folder,repository))
    target_tokens = [tok(row["target_text"],add_special_tokens=False)["input_ids"] for row in f["tasks"]]
    need(all(len(t)==1 for t in target_tokens))
    targets = [t[0] for t in target_tokens]
    data = inputs(tok,f,False)
    base = snapshot(net)
    banks,models,times = {},{},[]
    for i in range(4):
        order = METHODS[i:]+METHODS[:i]
        if i%2:
            order = order[::-1]
        log = dict(order=list(order))
        for name in order:
            (v,info),log[name] = timed(lambda:fit(net,data,targets,name))
            if i==0:
                banks[name] = v
                models[name] = dict(sha256=digest(v),backward=info["backward"])
                if name=="interval":
                    models[name]["bounds"] = info["units"]
            else:
                need(digest(v)==models[name]["sha256"])
            check(net,base)
        times.append(log)
        print("fit round",i,flush=True)
    train_panel = observe(net,data)
    for name,v in banks.items():
        dev = scoring(net,v,data,train_panel,targets)
        models[name].update(dev=dev,accepted=dev["hits"]==6 and dev["kept"]>=11)
        check(net,base)
    medians = {name:{key:median(record[name][key] for record in times[1:])
                     for key in ("cpu_ms","wall_ms")} for name in METHODS}
    code = {name:sha256((ROOT/name).read_bytes()).hexdigest() for name in
            ("PLAN.md","solve.py","prompts.py","train.py","evaluate.py","../source.py","../hull/gate.py",
             "../hull/replay.py","../joint/bank.py","../joint/replay.py","../margin/update.py",
             "../solve.py","../replay.py")}
    identity = dict(model=r["model"],revision=r["revision"],inputs=FILES,versions=VERSIONS,
                    code=code,candidates=models,new_prompts_seen=0,training_examples=36)
    return identity,dict(first_load=init,phases=times,median=medians),(net,tok,f,base,targets,banks)


def parse():
    parser = argparse.ArgumentParser()
    parser.add_argument("model",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--repository",default=".")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=False)
    return args


if __name__=="__main__":
    args = parse()
    identity,clock,_ = train(args.model,args.repository)
    save(args.out/"sealed.json",identity)
    save(args.out/"fit_time.json",clock)
    print({k:m["accepted"] for k,m in identity["candidates"].items()})
