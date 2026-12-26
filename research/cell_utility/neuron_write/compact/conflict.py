"""Observed-sample diagnostic. Count unavoidable collisions only within the same bank."""
from collections import Counter
import torch
from ..joint.bank import observe
from ..locality.project import project
from ..scope.evaluate import examples,held
from ..scope.gates import Gates
from ..scope.registry import words
from ..solve import batch,need
from ..source import load
from ..replay import save
from .train import args,HERE,read,fresh_third


def hits(kind,rows,gate,tok):
    positive = rows["registered"]+rows["rewrite"]
    strings = {s for s,_ in positive}
    normalized = {words(s) for s in strings}
    tokens = {tuple(r) for r in tok(list(strings),add_special_tokens=False)["input_ids"]}
    counts,seen = Counter(),set()
    active = []
    for s,i in rows[kind]:
        j = gate.predict(s)
        if j["member"]<0:
            continue
        enc = tuple(tok(s,add_special_tokens=False)["input_ids"])
        tag = dict(literal=s in strings,normalized=words(s) in normalized,token=enc in tokens,
                   strict=j["strict"]>=0,exact=j["exact"]>=0,repeat=enc in seen)
        seen.add(enc)
        counts.update(tag)
        counts["active"] += 1
        active.append((s,j["member"],tag))
    return counts,active


@torch.no_grad()
def run(folder,model,repo):
    net,tok,*_ = load(model,repo)
    lock = read(HERE/"sealed.json")
    prior = read(HERE/"results.json")
    blocks,_,patterns,table,info = fresh_third(folder,tok,lock["seed"])
    need(info==lock["pool"])
    ext,sig = held(folder)
    need(sig==prior["examples"])
    bybank = []
    total = Counter()
    for block in blocks:
        rows = examples(block,ext,patterns,table,lock["seed"])
        gate = Gates(block,table)
        q,active = hits("near",rows,gate,tok)
        q["rewrite_strict"] = sum(gate.predict(s)["strict"]==i for s,i in rows["rewrite"])
        for text,j,tag in active:
            t = block[j].new
            raw = observe(net,batch(tok,[text])).original[0].double()
            best,n = project(raw.numpy(),t,1.)
            a,b = raw.log_softmax(0),torch.from_numpy(best).log_softmax(0)
            loss = float((a.exp()*(a-b)).sum())
            q["differ"] += int(raw.argmax()!=t)
            q["free_kl"] += loss
            q["free_constraints"] += n
            for k,on in tag.items():
                if on:
                    q["free_kl_"+k] += loss
        total.update(q)
        bybank.append(q)
    need(total["active"]==prior["rows"]["sparse"]["near"]["active"])
    return dict(aggregate=total,banks=bybank,near=5120,examples=sig)


if __name__=="__main__":
    f,m,r,o = args()
    report = run(f,m,r)
    save(o/"conflict.json",report)
    print(report["aggregate"])
