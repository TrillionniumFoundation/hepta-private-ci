"""Compare real forward passes against a frozen last-position backend for every method."""
from collections import Counter
from hashlib import sha256
import json
import numpy as np
import torch

from ..contrast.data import training
from ..contrast.train import parse
from ..joint.bank import observe
from ..replay import check,save,timed
from ..solve import batch,need
from ..window.gate import update
from .data import HERE,held
from .gate import METHODS,forward
from .train import train


@torch.no_grad()
def measure(net,tok,instances,kind,rows,labels,words,times):
    out = {m:[] for m in METHODS}
    err = Counter()
    for i in range(0,len(rows),12):
        part = rows[i:i+12]
        need(len(part)==12)
        texts = [t[0] for t in part]
        data = batch(tok,texts)
        panel = observe(net,data)
        log = panel.original.double().log_softmax(-1)
        orig = log.argmax(-1)
        start = i//12%len(METHODS)
        for name in METHODS[start:]+METHODS[:start]:
            def predict():
                setup,pack = timed(lambda:batch(tok,texts))
                if name=="original":
                    active,v = torch.zeros(len(texts),6,dtype=torch.bool),None
                    route = {"cpu_ms":0.,"wall_ms":0.}
                else:
                    gate,v = instances[name]
                    active,route = timed(lambda:gate(part))
                scores,clock = timed(lambda:forward(net,setup,active,v))
                return scores,active,v,dict(tokens=pack,route=route,forward=clock)
            (scores,active,v,detail),total = timed(predict)
            for key,clock in dict(total=total,**detail).items():
                for timer,value in clock.items():
                    times[name][key+"_"+timer] += value
            cached = panel.original if v is None else update(net,panel,active,v)
            dev = float((scores-cached).abs().max())
            err[name] = max(err[name],dev)
            need(dev<.005 and torch.isfinite(scores).all())
            hit = active.any(1)
            if (~hit).any():
                need(torch.equal(scores[~hit],panel.original[~hit]))
            predicted = scores.argmax(1)
            if kind in ("transfer","paraphrase"):
                expected = torch.arange(6).repeat(2)
                good = predicted==torch.tensor(labels).repeat(2)
                correct = hit & (active.int().argmax(1)==expected)
                items = torch.stack((good,hit,correct),dim=1).int()
            else:
                good = predicted==orig
                after = scores.double().log_softmax(-1)
                kl = (log.exp()*(log-after)).sum(1)
                nll = -after[torch.arange(12),words[i:i+12]] if kind=="wiki" else torch.zeros_like(kl)
                items = torch.stack((good,hit,kl,nll),dim=1)
            out[name].extend(items.tolist())
    return {k:np.array(v) for k,v in out.items()},dict(err)


def summary(kind,values):
    good,uses = values[:,0],values[:,1]
    common = dict(count=len(values),rate=float(good.mean()),active=int(uses.sum()))
    if kind in ("transfer","paraphrase"):
        x = good.reshape((-1,1 if kind=="transfer" else 4,6))
        shape = x.sum(0)
        return dict(**common,hits=int(good.sum()),correct_gate=int(values[:,2].sum()),
                    by_task=shape.sum(0).tolist(),by_wording=shape.tolist(),
                    by_context=x.sum((1,2)).tolist())
    report = dict(**common,kept=int(good.sum()),kl=float(values[:,2].mean()),max_kl=float(values[:,2].max()))
    if kind=="wiki":
        report["nll"] = float(values[:,3].mean())
    if kind=="conflict":
        report["by_instruction"] = good.reshape(6,2,30).sum((0,2)).astype(int).tolist()
    return report


def gates(m,d,lock):
    local = {k:d[k]["rate"]>=.95 and d[k]["kl"]<=.005 for k in ("near","conflict","wiki")}
    return dict(dev=m!="original" and lock["methods"][m]["accepted"],**local,
                prefix=d["transfer"]["rate"]>=.75,reword=d["paraphrase"]["rate"]>=.50,
                each=bool((np.array(d["paraphrase"]["by_wording"]).max(0)>6).all()))


def evaluate(args,lock,assets):
    net,base,tok,f,labels,instances = assets
    seed = bytes.fromhex((HERE/"seed.txt").read_text())
    need(len(seed)==16)
    corpus = training(args.wiki,tok,f)[1]
    groups,contexts,words = held(args.wiki,tok,f,corpus,int.from_bytes(seed,"big"))
    raw,times = {m:{} for m in METHODS},{m:Counter() for m in METHODS}
    errors = {}
    for k,rows in groups.items():
        arrays,errors[k] = measure(net,tok,instances,k,rows,labels,words,times)
        for m,x in arrays.items():
            raw[m][k] = summary(k,x)
        need(np.array_equal(arrays["semantic"][:,1],arrays["adam"][:,1]))
        if k!="conflict":
            for a,b in (("semantic","unguarded"),("full","bare")):
                need(np.array_equal(arrays[a],arrays[b]))
        else:
            need(all(not raw[m][k]["active"] for m in METHODS if m not in ("bare","unguarded")))
        check(net,base)
        print("complete",k,flush=True)
    status = {m:gates(m,x,lock) for m,x in raw.items()}
    passes = {m:all(x.values()) for m,x in status.items()}
    a,b = raw["semantic"],raw["adam"]
    cpu = json.loads((HERE/"times.json").read_bytes())["median"]
    speed = (passes["semantic"] and passes["adam"] and all(a[k]["rate"]>=b[k]["rate"] for k in groups)
             and all(a[k]["kl"]<=b[k]["kl"] for k in ("wiki","near","conflict"))
             and cpu["semantic"]["total"]["cpu_ms"]<cpu["adam"]["total"]["cpu_ms"])
    return dict(raw=raw,seed=seed.hex(),prefixes=contexts,criteria=status,passes=passes,
                faster=speed,cache_errors=errors,restored=True,adoptions=0,
                seal=sha256((HERE/"sealed.json").read_bytes()).hexdigest()),times


if __name__=="__main__":
    args = parse()
    lock,cost,assets = train(args)
    need(lock==json.loads((HERE/"sealed.json").read_bytes()))
    (result,times),total = timed(lambda:evaluate(args,lock,assets))
    save(args.out/"results.json",result)
    save(args.out/"timing.json",dict(inference=times,repeat_train=cost,all_evaluation=total))
    print("passes",result["passes"],result["faster"])
