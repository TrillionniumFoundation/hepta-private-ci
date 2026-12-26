"""Retain the previous gate, use one frozen trunk, check the main intervention on the full model."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
import numpy as np
import torch

from ..contrast.data import training
from ..contrast.train import parse
from ..joint.bank import observe
from ..joint.replay import inputs,metrics
from ..replay import check,save,timed
from ..semantic.data import development,held
from ..semantic.evaluate import summary
from ..semantic.gate import forward
from ..solve import batch,need
from ..window.gate import update
from .certificate import radius2
from .train import train,HERE


@torch.no_grad()
def measure(assets,lock,kind,bundle,words,clocks):
    net,_,tok,f,y,old,cols = assets
    result = {k:[] for k in [*cols,"original"]}
    gate = old["semantic"][0]
    eps = net.gpt_neox.final_layer_norm.eps
    usable,active_good,miss,over,max_drift = 0,0,0,0,0.
    minimum,worst = None,0.
    for start in range(0,len(bundle),12):
        part = bundle[start:start+12]
        (data,active),time = timed(lambda:(batch(tok,[r[0] for r in part]),gate(part)))
        clocks["gate_tokens"] += time["cpu_ms"]
        p,time = timed(lambda:observe(net,data))
        clocks["trunk_reference"] += time["cpu_ms"]
        actual,time = timed(lambda:forward(net,data,active,cols["dual"]))
        clocks["full_dual"] += time["cpu_ms"]
        radii = [radius2(x,eps) for x in p.base.numpy()]
        inside = torch.tensor([v<=16 for v in radii])
        worst = max(worst,float(max(radii))**.5)
        over += int((~inside).sum())
        used = active.any(1)
        need(torch.equal(actual[~used],p.original[~used]))
        pred = active.int().argmax(1)
        expected = torch.arange(6).repeat(2)
        correct = used & (pred==expected)
        targets = torch.tensor(y)
        selected = targets[pred]
        is_positive = kind in ("transfer","paraphrase")
        valid = inside & used
        usable += int(valid.sum())
        if is_positive:
            active_good += int((correct&inside).sum())
            miss += int((correct&inside&(actual.argmax(1)!=targets[expected])).sum())
        if valid.any():
            main = actual[valid].clone()
            index = torch.arange(len(main)),selected[valid]
            first = main[index].clone()
            main[index] = -torch.inf
            distance = first-main.amax(1)
            low = float(distance.min())
            minimum = low if minimum is None else min(low,minimum)
        base = p.original.double().log_softmax(-1)
        for name in result:
            if name=="original":
                out = p.original
                use = hit = torch.zeros_like(used)
            else:
                out,time = timed(lambda:update(net,p,active,cols[name]))
                clocks["cached_"+name] += time["cpu_ms"]
                use,hit = used,correct
                if name=="dual":
                    max_drift = max(max_drift,float((out-actual).abs().max()))
                    need(max_drift<.005 and torch.equal(out.argmax(1),actual.argmax(1)))
                    out = actual
            need(torch.isfinite(out).all())
            pos = out.argmax(1)
            if is_positive:
                v = torch.stack((pos==targets[expected],use,hit),dim=1).int()
            else:
                after = out.double().log_softmax(-1)
                kl = (base.exp()*(base-after)).sum(-1)
                nll = -after[torch.arange(12),words[start:start+12]] if kind=="wiki" else torch.zeros_like(kl)
                v = torch.stack((pos==base.argmax(1),use,kl,nll),dim=1)
            result[name].extend(v.tolist())
    stats = {k:summary(kind,np.array(v)) for k,v in result.items()}
    return stats,dict(outside=over,maximum=worst,bounded_open=usable,positive_inside=active_good,
                      positive_miss=miss,minimum_margin=minimum,drift=max_drift)


@torch.no_grad()
def evaluate(args,assets,lock):
    net,base,tok,f,y,old,cols = assets
    prev = json.loads((HERE/"../semantic/results.json").read_bytes())
    corpus = training(args.wiki,tok,f)[1]
    groups,prefixes,words = held(args.wiki,tok,f,corpus,int(prev["seed"],16))
    need(prefixes==prev["prefixes"])
    data = inputs(tok,f,False)
    panel = observe(net,data)
    active = old["semantic"][0](development(f))
    dev = metrics(forward(net,data,active,cols["dual"]),panel.original,y)
    clocks = Counter()
    raw,details = {},{}
    for k,bundle in groups.items():
        stats,checks = measure(assets,lock,k,bundle,words,clocks)
        details[k] = checks
        for n,row in stats.items():
            raw.setdefault(n,{})[k] = row
            if n in ("original","adam","semantic"):
                oldrow = prev["raw"][n][k]
                for j in ("count","active","kept" if "kept" in row else "hits"):
                    need(row[j]==oldrow[j])
        check(net,base)
        print(k,checks,flush=True)
    a,b = raw["dual"],raw["adam"]
    certified = all(q["qualified"] and F(q["bound"])>=F(1,2) for q in lock["rows"]["dual"]["words"])
    conditional = certified and all(r["positive_miss"]==0 for r in details.values())
    all_correct = all(a[k]["correct_gate"]==a[k]["hits"]==details[k]["positive_inside"]
                      for k in ("transfer","paraphrase"))
    guard = ("wiki","near","conflict")
    quality = (dev["hits"]==6 and dev["kept"]>=11 and a["transfer"]["rate"]>=.75 and
               a["paraphrase"]["rate"]>=.5 and min(map(max,zip(*a["paraphrase"]["by_wording"])))>6 and
               all(a[k]["rate"]>=.95 and a[k]["kl"]<=.005 and a[k]["kl"]<=b[k]["kl"] for k in guard)
               and all(a[k]["rate"]>=b[k]["rate"] for k in groups))
    report = dict(lock=sha256((HERE/"sealed.json").read_bytes()).hexdigest(),dev=dev,raw=raw,
                  proof=certified,conditional=conditional,coverage=all_correct,complete=quality,
                  checks=details,restored=True,adoptions=0)
    return report,clocks


if __name__=="__main__":
    a = parse()
    lock,cost,assets = train(a)
    need(lock==json.loads((HERE/"sealed.json").read_bytes()))
    (report,clocks),total = timed(lambda:evaluate(a,assets,lock))
    save(a.out/"results.json",report)
    save(a.out/"timing.json",dict(train=cost,all=total,cpu_ms=clocks))
    print(report["conditional"],report["coverage"],report["complete"])
