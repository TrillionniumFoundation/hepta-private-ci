"""Rebuild the sealed edits, then score all real MLP variants without a task selector."""
from hashlib import sha256
import json
import numpy as np
import torch
from torch.nn import functional as fn
from ..joint.bank import install,observe
from ..joint.replay import inputs,metrics,scoring
from ..replay import check,save,timed
from ..solve import batch,final,index,need
from .prompts import generate
from .train import ROOT,METHODS,train,parse


@torch.no_grad()
def panel_scores(net,tok,group,texts,banks,targets):
    rows = {k:[] for k in (*METHODS,"original")}
    max_error = {k:0. for k in METHODS}
    for start in range(0,len(texts),24):
        data = batch(tok,texts[start:start+24])
        obs = observe(net,data)
        ref = obs.original
        orig = ref.argmax(-1)
        for name in rows:
            if name=="original":
                logits = ref
            else:
                bank = banks[name]
                with install(net,bank):
                    logits = net(**data).logits[index(data)]
                err = float((logits-obs.predict(net,bank)).abs().max())
                need(err<.005)
                max_error[name] = max(max_error[name],err)
            need(torch.isfinite(logits).all())
            if group=="transfer":
                labels = torch.tensor(targets).repeat(4)
                hit = logits.argmax(-1)==labels
                if name=="original":
                    rows[name].extend([[int(x),0,0,0] for x in hit])
                else:
                    idx = torch.arange(len(labels))%6
                    which = torch.arange(len(labels))
                    bank = banks[name]
                    responses = fn.gelu(obs.activations(bank))
                    ratio = responses[which,idx]/fn.gelu(torch.tensor(8.))
                    # Diagnostic only. An oracle chooses the correct unit and suppresses every other one.
                    forced = final(net,obs.base+fn.gelu(torch.tensor(8.))*bank[idx,129:])
                    oracle = forced.argmax(-1)==labels
                    cross = ((responses>0).sum(-1)-(responses[which,idx]>0).long())>0
                    rows[name].extend([[int(a),float(b),int(c),int(d)] for a,b,c,d in
                                       zip(hit,ratio,oracle,cross,strict=True)])
            else:
                before = ref.double().log_softmax(-1)
                after = logits.double().log_softmax(-1)
                kl = (before.exp()*(before-after)).sum(-1)
                same = logits.argmax(-1)==orig
                active = (torch.zeros_like(same) if name=="original" else
                          (obs.activations(banks[name])>0).any(-1))
                rows[name].extend([[int(a),float(b),int(c)] for a,b,c in zip(same,kl,active,strict=True)])
    return rows,max_error


def summarize(rows,transfer):
    arr = np.array(rows)
    need(len(rows)==288)
    if transfer:
        hits = arr[:,0].astype(int).reshape(48,6)
        counts = hits.sum(1)
        inside = (arr[:,1]>=.5)&(arr[:,1]<=1.5)
        return dict(hits=int(hits.sum()),rate=float(hits.mean()),per_task=hits.sum(0).tolist(),
                    per_prefix=counts.tolist(),inside=int(inside.sum()),cross=int(arr[:,3].sum()),
                    missed_inside=int((inside & (arr[:,0]==0)).sum()),
                    forced=int(arr[:,2].sum()),failures_fixed_by_oracle=int(((arr[:,0]==0)&(arr[:,2]==1)).sum()))
    return dict(kept=int(arr[:,0].sum()),retention=float(arr[:,0].mean()),kl=float(arr[:,1].mean()),
                max_kl=float(arr[:,1].max()),positive=int(arr[:,2].sum()),
                changes_by_prompt=(12-arr[:,0].astype(int).reshape(12,24).sum(0)).tolist())


def interval(ours,theirs):
    diff = (np.array(ours["per_prefix"])-np.array(theirs["per_prefix"]))/6
    chosen = np.random.default_rng(182615).integers(0,48,size=(4000,48))
    return dict(rate_difference=float(diff.mean()),percentile95=np.quantile(diff[chosen].mean(1),[.025,.975]).tolist(),
                improved=int((diff>0).sum()),worse=int((diff<0).sum()),equal=int((diff==0).sum()))

def study(payload,receipt,seed):
    net,tok,f,base,targets,banks = payload
    prefixes,groups = generate(seed,f)
    data = inputs(tok,f,True)
    obs = observe(net,data)
    raw = {name:{"original_panel":scoring(net,bank,data,obs,targets)} for name,bank in banks.items()}
    raw["original"] = {"original_panel":metrics(obs.original,obs.original,targets)}
    check(net,base)
    errors = {}
    for key,texts in groups.items():
        values,errors[key] = panel_scores(net,tok,key,texts,banks,targets)
        for name,observations in values.items():
            raw[name][key] = summarize(observations,key=="transfer")
        check(net,base)
        print(key,"passed",flush=True)
    accepted = {name:(name if entry["accepted"] else "original") for name,entry in receipt["candidates"].items()}
    ours = raw[accepted["interval"]]
    old = ours["original_panel"]
    comparisons = {name:interval(ours["transfer"],raw[accepted[name]]["transfer"]) for name in METHODS[1:]}
    gates = dict(acceptance=accepted["interval"]=="interval",old_prefixes=old["prefixes"]>=18,
                 old_keep=old["kept"]==12 and old["kl"]<=.005,
                 new_prefixes=ours["transfer"]["rate"]>=.75,
                 beats_previous=comparisons["normalized"]["rate_difference"]>0)
    for k in ("ordinary","similar"):
        gates[k] = ours[k]["retention"]>=.95 and ours[k]["kl"]<=.005
    return dict(seed_hex=f"{seed:032x}",prefixes=prefixes,raw=raw,post_gate=accepted,
                comparisons=comparisons,quality=gates,maximum_cache_error=errors,restored=True,
                seal=sha256((ROOT/"sealed.json").read_bytes()).hexdigest(),new_tasks=0,adoptions=0)


if __name__=="__main__":
    args = parse()
    receipt,clock,payload = train(args.model,args.repository)
    need(receipt==json.loads((ROOT/"sealed.json").read_bytes()))
    seed = bytes.fromhex((ROOT/"seed.txt").read_text().strip())
    need(len(seed)==16)
    result,clock["scoring"] = timed(lambda:study(payload,receipt,int.from_bytes(seed,"big")))
    # Use the first sealed timing exercise for the speed test, never choose between replicas.
    first = json.loads((ROOT/"fit_time.json").read_bytes())["median"]
    result["faster_first"] = first["interval"]["cpu_ms"]<first["bp"]["cpu_ms"]
    result["passed"] = result["faster_first"] and all(result["quality"].values())
    save(args.out/"results.json",result)
    save(args.out/"timing.json",clock)
    print(result["quality"],result["faster_first"])
