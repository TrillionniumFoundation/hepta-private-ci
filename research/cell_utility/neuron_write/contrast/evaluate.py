"""Score actual expanded networks on unexposed combinations and held WikiText contexts."""
from hashlib import sha256
import json
import numpy as np
import torch
from ..interval.evaluate import interval
from ..joint.bank import install,observe
from ..replay import check,save,timed
from ..solve import batch,index,need
from .data import challenge
from .fit import METHODS
from .train import HERE,parse,run


@torch.no_grad()
def score(net,tok,targets,inst,name,texts,words):
    rows = {k:[] for k in (*inst,"original")}
    cache = {k:0. for k in inst}
    for begin in range(0,len(texts),12):
        data = batch(tok,texts[begin:begin+12])
        layer = observe(net,data)
        ref = layer.original
        orig = ref.argmax(-1)
        lp = ref.double().log_softmax(-1)
        for k in rows:
            if k=="original":
                z = ref
                active = torch.zeros_like(orig)
            else:
                bank = inst[k]
                with install(net,bank):
                    z = net(**data).logits[index(data)]
                need(torch.isfinite(z).all())
                err = float((z-layer.predict(net,bank)).abs().max())
                need(err<.005)
                cache[k] = max(cache[k],err)
                active = (layer.activations(bank)>0).any(-1)
            pred = z.argmax(-1)
            if name=="transfer":
                rows[k].extend((pred==torch.tensor(targets).repeat(2)).tolist())
            else:
                after = z.double().log_softmax(-1)
                kl = (lp.exp()*(lp-after)).sum(-1)
                if name=="wiki":
                    nll = -after[torch.arange(12),torch.tensor(words[begin:begin+12])]
                else:
                    nll = torch.zeros(12)
                rows[k].extend(list(zip((pred==orig).tolist(),kl.tolist(),active.tolist(),nll.tolist())))
    return {k:np.array(v) for k,v in rows.items()},cache


def summary(group,x):
    if group=="transfer":
        x = x.reshape(48,6).astype(int)
        return dict(hits=int(x.sum()),rate=float(x.mean()),
                    per_task=x.sum(0).tolist(),per_prefix=x.sum(1).tolist())
    result = dict(kept=int(x[:,0].sum()),count=len(x),retention=float(x[:,0].mean()),
                  kl=float(x[:,1].mean()),max_kl=float(x[:,1].max()),active=int(x[:,2].sum()))
    if group=="wiki":
        result.update(nll=float(x[:,3].mean()))
    else:
        result.update(changed_by_prompt=(12-x[:,0].reshape(12,24).astype(int).sum(0)).tolist())
    return result


def paired(data,other,group):
    delta = data-other
    if group!="wiki":
        delta = delta.reshape(12,24,-1).mean(1)
    indices = np.random.default_rng(61753).integers(0,len(delta),size=(4000,len(delta)))
    metrics = [("retention",0),("kl",1)]
    if group=="wiki":
        metrics.append(("nll",3))
    return {name:dict(difference=float(delta[:,j].mean()),
                      interval=np.quantile(delta[indices,j].mean(1),[.025,.975]).tolist()) for name,j in metrics}

def evaluate(payload,receipt,seed,wiki):
    net,tok,f,base,targets,text,inst = payload
    prefixes,groups,words = challenge(wiki,tok,f,seed,text)
    accepted = {k:(k if v["accepted"] else "original") for k,v in receipt["methods"].items()}
    raw = {k:{} for k in (*inst,"original")}
    error,contrasts = {},{}
    for name,items in groups.items():
        data,error[name] = score(net,tok,targets,inst,name,items,words)
        for method,values in data.items():
            raw[method][name] = summary(name,values)
        ours = accepted["both"]
        if name=="transfer":
            contrasts[name] = {k:interval(raw[ours][name],raw[accepted[k]][name]) for k in METHODS[1:]}
        else:
            contrasts[name] = {k:paired(data[ours],data[accepted[k]],name) for k in METHODS[1:]}
            contrasts[name]["original"] = paired(data[ours],data["original"],name)
        check(net,base)
        print(name,"checked",flush=True)
    main = raw[accepted["both"]]
    med = json.loads((HERE/"fit_time.json").read_bytes())["median"]
    gates = dict(dev=accepted["both"]=="both",hit=main["transfer"]["rate"]>=.75,
                 locality=main["near"]["kl"]<raw[accepted["interval"]]["near"]["kl"],
                 speed=med["both"]["cpu_ms"]<med["cold"]["cpu_ms"])
    for key in ("near","wiki"):
        gates[key] = main[key]["retention"]>=.95 and main[key]["kl"]<=.005
    return dict(prefixes=prefixes,raw=raw,cache_errors=error,post_gate=accepted,seed_hex=f"{seed:032x}",
                gates=gates,passed=all(gates.values()),restored=True,new_tasks=0,adoptions=0,
                paired=contrasts,seal=sha256((HERE/"sealed.json").read_bytes()).hexdigest())


if __name__=="__main__":
    args = parse()
    receipt,cpu,payload = run(args.model,args.wiki,args.repository)
    need(receipt==json.loads((HERE/"sealed.json").read_bytes()))
    seed = bytes.fromhex((HERE/"seed.txt").read_text().strip())
    need(len(seed)==16)
    result,cpu["evaluation"] = timed(lambda:evaluate(payload,receipt,int.from_bytes(seed,"big"),args.wiki))
    save(args.out/"results.json",result)
    save(args.out/"timing.json",cpu)
    print(result["gates"])
