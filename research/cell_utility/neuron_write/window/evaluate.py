"""Full network comparisons. Same positions scored with offline and streaming gates."""
from collections import Counter
from hashlib import sha256
import json
import numpy as np
import torch
from ..contrast.train import parse
from ..joint.bank import observe
from ..replay import check,save,timed
from ..solve import batch,index,need
from .data import panel
from .fit import infer
from .gate import METHODS,norm,update
from .train import HERE,train


def summary(name,arr):
    if name in ("transfer","reword"):
        a = arr[:,0].reshape(-1,6).astype(int)
        grouped = a.reshape(-1,6 if name=="transfer" else 12)
        return dict(hits=int(a.sum()),rate=float(a.mean()),by_task=a.sum(0).tolist(),
                    by_prefix=grouped.sum(1).tolist(),active=int(arr[:,2].sum()))
    result = dict(kept=int(arr[:,0].sum()),count=len(arr),rate=float(arr[:,0].mean()),
                  kl=float(arr[:,1].mean()),max_kl=float(arr[:,1].max()),active=int(arr[:,2].sum()))
    if name=="wiki":
        result["nll"] = float(arr[:,3].mean())
    return result


def compare(name,values,ref):
    n = 48 if name=="transfer" else len(values) if name=="wiki" else 12
    delta = (values-ref).reshape(n,-1,4).mean(1)
    rng = np.random.default_rng(7725191)
    weights = rng.multinomial(n,np.full(n,1/n),size=4000)/n
    return {k:dict(change=float(delta[:,j].mean()),bounds=np.quantile(weights@delta[:,j],[.025,.975]).tolist())
            for j,k in enumerate(("rate","kl","active","nll"))}


@torch.no_grad()
def measure(net,tok,name,inputs,targets,truth,inst,clocks):
    out = {m:[] for m in METHODS}
    errors = Counter()
    for start in range(0,len(inputs),12):
        data = batch(tok,inputs[start:start+12])
        idx = index(data)
        base = observe(net,data)
        original = base.original.double().log_softmax(-1)
        pos = original.argmax(-1)
        hidden = net(**data,output_hidden_states=True,use_cache=False).hidden_states
        layers = {k:norm(hidden[k]) for k in (1,5)}
        layers[-1] = data["input_ids"].unsqueeze(-1)
        j = (start//12)%len(METHODS)
        for m in METHODS[j:]+METHODS[:j]:
            (z,actual),cost = timed(lambda:infer(net,data,inst[m]))
            clocks[m] += cost["cpu_ms"]
            active = torch.zeros_like(pos)
            if m=="original":
                need(torch.equal(z,base.original))
                cached = base.original
            elif m=="contrast":
                v = inst[m][1]
                active = (base.activations(v)>0).any(-1)
                cached = base.predict(net,v)
            else:
                gate,v = inst[m]
                expected = gate.accept(layers[gate.layer],data["attention_mask"],True)
                need(torch.equal(expected,actual))
                cached = update(net,base,expected,v)
                active = actual.any(-1)
            err = float((z-cached).abs().max())
            need(err<.005 and torch.isfinite(z).all())
            errors[m] = max(errors[m],err)
            pred = z.argmax(-1)
            if name in ("transfer","reword"):
                success = pred==torch.tensor(targets).repeat(2)
                kl = torch.zeros_like(pos)
            else:
                success = pred==pos
                after = z.double().log_softmax(-1)
                kl = (original.exp()*(original-after)).sum(-1)
            nll = -after[torch.arange(12),truth[start:start+12]] if name=="wiki" else torch.zeros_like(pos)
            out[m].extend(zip(success.tolist(),kl.tolist(),active.tolist(),nll.tolist()))
    return {m:np.array(v) for m,v in out.items()},dict(errors)


def run(assets,receipt,wiki,seed):
    net,base,tok,f,y,corpus,inst = assets
    prefixes,groups,words = panel(wiki,tok,f,corpus,seed)
    speeds = json.loads((HERE/"times.json").read_bytes())["median"]
    clocks = Counter()
    accepted = {k:k if v["accepted"] else "original" for k,v in receipt["methods"].items()}
    accepted["original"] = "original"
    raw,errors,paired = {k:{} for k in METHODS},{},{}
    for name,texts in groups.items():
        a,errors[name] = measure(net,tok,name,texts,y,words,inst,clocks)
        for k,x in a.items():
            raw[k][name] = summary(name,x)
        paired[name] = {k:compare(name,a[accepted["prototype"]],a[accepted[k]]) for k in METHODS[1:]}
        check(net,base)
        print("evaluated",name,flush=True)
    def locality(x):
        return x["rate"]>=.95 and x["kl"]<=.005
    v = raw[accepted["prototype"]]
    control = raw[accepted["adam"]]
    gates = dict(dev=accepted["prototype"]=="prototype",prefix=v["transfer"]["rate"]>=.75,
                 near=locality(v["near"]),wiki=locality(v["wiki"]),reword=v["reword"]["rate"]>=.5,
                 conflict=locality(v["conflict"]))
    speed = (accepted["adam"]=="adam" and accepted["prototype"]=="prototype" and
             all(v[k]["rate"]>=control[k]["rate"] for k in groups) and
             all(v[k]["kl"]<=control[k]["kl"] for k in ("near","wiki","conflict")) and
             speeds["prototype"]["total"]["cpu_ms"]<speeds["adam"]["total"]["cpu_ms"])
    data = dict(raw=raw,errors=errors,paired=paired,post_gate=accepted,criteria=gates,
                context=all(gates[k] for k in ("dev","prefix","near","wiki")),
                semantics=all(gates.values()),faster_same_gate=speed,adoptions=0,restored=True,
                seed_hex=f"{seed:032x}",prefixes=prefixes,seal=sha256((HERE/"sealed.json").read_bytes()).hexdigest())
    return data,dict(inference_cpu_ms=clocks)


if __name__=="__main__":
    a = parse()
    receipt,cpu,assets = train(a.model,a.wiki,a.repository)
    need(receipt==json.loads((HERE/"sealed.json").read_bytes()))
    seed = bytes.fromhex((HERE/"seed.txt").read_text().strip())
    need(len(seed)==16)
    (result,timing),elapsed = timed(lambda:run(assets,receipt,a.wiki,int.from_bytes(seed,"big")))
    save(a.out/"results.json",result)
    save(a.out/"timing.json",dict(evaluation=elapsed,**timing,**cpu))
    print(result["criteria"])
