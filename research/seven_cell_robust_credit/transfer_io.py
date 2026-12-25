"""Process-separated, actual prefix-only routing and partial C feature reads."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from circuit import Circuit, digest, encode
from evaluate import require
from paid import fresh, neighbors, predict, provide, vote, write
from transfer import HERE
import transfer
import veto


def load(name):
    return json.loads((HERE/name).read_bytes())


def prepare(study, root, out):
    sources = transfer.SOURCES if study==transfer else veto.FILES
    pin = load("transfer_lock.json")["data"] if study==transfer else load("veto_lock.json")["source"]
    visible, answers, payload = {},{},bytearray()
    for i,(name,*_) in enumerate(sources):
        x,y,parts,meta = study.source(root,i)
        require(meta==pin[name],"source")
        for seed in range(32):
            z,labels,r,a,b = study.view(x,y,parts,i,seed)
            k = f"{i}_{seed}"
            w = z.shape[1]//2
            visible[k]=z[:r]
            visible[k+"_y"]=labels[:r]
            visible[k+"_a"]=z[r:a,:w]
            visible[k+"_c"]=z[b:,:w]
            visible[k+"_offset"]=len(payload)
            answers[k]=labels[b:]
            payload.extend(z[b:,w:].tobytes())
    write(out/"paid.bin",payload)
    fresh(out/"visible.npz",visible)
    fresh(out/"sealed.npz",answers)


def route(study, visible, masks, replay, out):
    lock = load("transfer_lock.json" if study==transfer else "veto_lock.json")
    libs,policy = (lock["libraries"],lock["policy"]) if study==transfer else (lock["libs"],lock["sha"])
    api = Circuit(replay)
    require(api.libs==libs and digest(masks)==policy,"pinned policies")
    choices = json.loads(masks.read_bytes())
    if study==transfer:
        choices=[row[0] for row in choices]
    orders = {arm:[] for arm in study.ARMS}
    with np.load(visible,allow_pickle=False) as data:
        for (i,seed,metric),routes in zip(np.ndindex(6,32,2),choices,strict=True):
            k=f"{i}_{seed}"
            c,bank,labels,a = [data[k+suffix] for suffix in ("_c","","_y","_a")]
            prefix = bank[:,:c.shape[1]]
            width = bank.shape[1]-c.shape[1]
            near,r = neighbors(c,prefix,metric)
            _,ra = neighbors(a,prefix,metric)
            median = int(np.sort(ra)[(len(a)-1)//2])
            low,votes = vote(labels,near)
            groups = [api.call("perceive", int(count), int(labels[idx]==pred), int(radius), median)
                      for idx,pred,count,radius in zip(near[:,0],low,votes,r,strict=True)]
            for arm,mask in zip(study.ARMS,routes,strict=True):
                chosen = []
                remaining = width*len(c)
                for j,g in enumerate(groups):
                    amount = api.call("read_gate",mask,g,width,remaining)
                    require(amount==width*(mask>>g&1),"budget")
                    if amount:
                        chosen.append(j)
                        remaining -= amount
                orders[arm].append([k,metric,int(data[k+"_offset"]),width,low.tolist(),chosen])
    for arm in study.ARMS:
        write(out/(arm+".order"),encode(orders[arm]))
    print(json.dumps(dict(api.calls)))


def account(study, out):
    if study==transfer:
        expected=load("transfer_results.json")["sources"]
        splits=("pool","outer","protected")
        sources=transfer.SOURCES
    else:
        expected={k:{"totals":v["raw"]} for k,v in load("veto_results.json")["panels"].items()}
        splits=("pool","outer","veto","union","veto_tuned","triple")
        sources=veto.FILES
    orders, outputs, report = {}, {}, {}
    with np.load(out/"sealed.npz",allow_pickle=False) as keys:
        for arm in study.ARMS:
            order,features,result = [out/(arm+ext) for ext in (".order",".bin",".out")]
            orders[arm]=json.loads(order.read_bytes())
            outputs[arm]=json.loads(result.read_bytes())
            totals=Counter()
            by_source={name:Counter() for name in expected}
            for (i,seed,metric),row,request in zip(np.ndindex(6,32,2),outputs[arm],orders[arm],strict=True):
                k,m,answer,reads,distances=row
                require([k,m]==[f"{i}_{seed}",metric]==request[:2] and len(answer)==len(keys[k]),"output")
                require(len(request[-1])==reads,"ledger")
                hits=int(np.sum(keys[k]==answer))
                costs=dict(hits=hits,reads=reads,score=16*hits-reads,comparisons=distances,
                           bytes=reads*request[3],rows=len(answer))
                by_source[sources[i][0]].update(costs)
                totals.update(costs)
            require(features.stat().st_size==totals["bytes"],"delivery")
            for name,stats in by_source.items():
                require([stats[k] for k in ("hits","reads","score")]==expected[name]["totals"][arm],
                        f"heldout score {arm} {name}")
            report[arm]=dict(total=totals,sources=by_source,
                             sha256=[digest(f) for f in (order,features,result)])
        breakdown = {}
        for arm in splits:
            tally=Counter()
            for base,child,a,b in zip(orders["combined"],orders[arm],outputs["combined"],outputs[arm],strict=True):
                saved,extra = set(base[-1])-set(child[-1]),set(child[-1])-set(base[-1])
                require(base[:5]==child[:5] and a[:2]==b[:2],"prefix disagreement")
                for j,(u,v,y) in enumerate(zip(a[2],b[2],keys[a[0]],strict=True)):
                    if j in saved or j in extra:
                        side = "saved" if j in saved else "extra"
                        tally[side]+=1
                        tally[side+"_changed"]+=int(u!=v)
                        tally[side+"_better"]+=int(v==y and u!=y)
                        tally[side+"_worse"]+=int(u==y and v!=y)
                    else:
                        require(u==v,"changed despite identical action")
            gain=sum(16*(tally[k+"_better"]-tally[k+"_worse"]) for k in ("saved","extra"))
            require(gain+tally["saved"]-tally["extra"]==
                    report[arm]["total"]["score"]-report["combined"]["total"]["score"], "decomposition")
            breakdown[arm]=tally
    return dict(arms=report,change=breakdown)


def main(study, root, masks, replay, out):
    out.mkdir(mode=0o700)
    def call(name,*args):
        return subprocess.check_output([sys.executable,"-B",__file__,study.__name__,name,*map(str,args)])
    call("prepare",root,out)
    calls=json.loads(call("route",out/"visible.npz",masks,replay,out))
    for arm in study.ARMS:
        order,delivery,result=[out/(arm+ext) for ext in (".order",".bin",".out")]
        call("provide",out/"paid.bin",order,delivery)
        call("predict",out/"visible.npz",order,delivery,result)
    report=account(study,out)
    report.update(calls=calls,scalar_pin=digest(HERE/(study.__name__+"_results.json")))
    print(json.dumps(report,sort_keys=True,indent=2))


if __name__=="__main__":
    jobs={"run":main,"prepare":prepare,"route":route,"provide":provide,"predict":predict}
    args=sys.argv[1:]
    study=transfer
    if args[0] in ("transfer","veto"):
        study={"transfer":transfer,"veto":veto}[args.pop(0)]
    extra=[] if args[0] in ("provide","predict") else [study]
    jobs[args[0]](*extra,*map(Path,args[1:]))
