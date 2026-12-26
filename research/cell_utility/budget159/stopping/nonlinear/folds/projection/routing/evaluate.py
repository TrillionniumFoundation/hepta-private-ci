"""Use identical model inputs on both sides of an authorization boundary."""
import sys
import json
from pathlib import Path
import numpy as np

from learn import HERE,accepts,calibration_text,context,need,sha,tick,train,write
from gates import features,phrases,trusted
from update import logprobs
sys.path.insert(0,str(HERE.parent/"variation"))
from scale import counts


def flags(x,plain,hard,terminal,valid,enabled):
    z = features(x)
    use = np.array([trusted(enabled,bool(v)) for v in valid])
    return dict(off=np.zeros(len(x),bool),always=np.ones(len(x),bool),
                end=terminal,syntax=valid,plain=z@plain>0,hard=z@hard>0,host=use)


def measure(net,w,x,h,masks):
    before = logprobs(net.logits(h))
    after = logprobs(net.logits(h+x@w))
    old,new = before.argmax(axis=1),after.argmax(axis=1)
    delta = before-after
    kl = np.sum(np.exp(before)*delta,axis=1)
    per = np.max(abs(delta),axis=1)
    result = {}
    for name,mask in masks.items():
        need(mask.shape==(len(x),) and mask.dtype==bool)
        result[name] = dict(rows=len(x),active=int(mask.sum()),changed=int(np.sum(mask&(old!=new))),
               kl=max(0.,float(kl[mask].sum()/len(mask))),peak=float(per[mask].max(initial=0)))
    return result,old,new


def text(net,tokens,anchors):
    ordinary,tail = calibration_text(net,tokens,False)
    def chunks(s):
        z = tokens.encode(s)
        return [z[:i] for i in range(1,len(z)+1)]
    ids = [z for s in phrases(False) for z in chunks(s)]
    story = [1,*net.logits(anchors[1]).argmax(axis=1).tolist()]
    return dict(ordinary=(*ordinary,ids),hair=(*tail,[tokens.encode(s+"\u200a") for s in phrases(False)]),
                story=(*anchors,[story[:j] for j in range(1,len(story))]))


def evaluate(net,w,test,panel,widths):
    p,bits,ids,x,h,code,invalid,rest,rows = panel
    decode = np.full(len(net.unembed),-1)
    decode[ids] = np.arange(len(ids))
    out = []
    clocks = []
    for mask,delta,plain,hard in rows:
        sample = {}
        timer = {}
        sequences = [context(s,"vocab") for s in bits[mask]]
        def valid(z):
            return accepts(z,widths,len(ids))
        ok = np.array([valid(z) for z in sequences])
        use = np.unique(code[mask])
        chosen = np.unique(bits,axis=0)[use]
        z = [context(s,"vocab") for s in chosen]
        bad = [s[:2]+s[1:] for s in z]
        samples = dict(**test,mutants=(invalid[use],rest[use],bad))
        for tag,(k,v,seq) in samples.items():
            need(len(seq)==len(k)==len(v))
            select = flags(k,plain,hard,np.array([r[-1]==511 for r in seq]),
                           np.array([valid(r) for r in seq]),False)
            result,_,_ = measure(net,delta,k,v,select)
            sample[tag] = result
        t = tick()
        keys = x[mask]
        on = flags(keys,plain,hard,np.ones(len(keys),bool),ok,True)
        off = flags(keys,plain,hard,np.ones(len(keys),bool),ok,False)
        timer["all_flags"] = (tick()-t).tolist()
        t = tick()
        change,before,after = measure(net,delta,keys,h[mask],on)
        sample["denied"],_,_ = measure(net,delta,keys,h[mask],off)
        timer["paired_comparison"] = (tick()-t).tolist()
        groups = np.unique(np.column_stack((p.source,p.group,p.trial))[mask],
                           axis=0,return_inverse=True)[1].ravel()
        for m,r in change.items():
            errors = int(np.sum(~on[m]))+int(off[m].sum())
            need(errors==len(keys) if m!="host" else errors==int(np.sum(~ok)))
            xp = decode[np.where(on[m],after,before)]
            r.update(counts(xp,p.y[mask],groups))
            r["pair_errors"] = errors
        sample["task"] = change
        out.append(sample)
        clocks.append(timer)
    for fold,before in zip(out,w["folds"],strict=True):
        need(all(fold["task"]["always"][k]==v for k,v in before["vocab_direct"].items()))
    return out,clocks


def main(root,folder):
    doc,_,table,net,tokens,widths,anchors = train(root,folder,False)
    need(doc==json.loads((HERE/"routes.json").read_bytes()))
    old = json.loads((HERE.parent/"variation/var_eval.json").read_bytes())
    pins = ("evaluate.py","routes.json","../variation/var_eval.json")
    report = dict(pins={k:sha(HERE/k) for k in pins})
    test = text(net,tokens,anchors)
    clocks = {}
    for domain,panel in table.items():
        report[domain],clocks[domain] = evaluate(net,old[domain],test,panel,widths)
    write(root/"routed.json",report)
    write(root/"routed_time.json",clocks)


if __name__=="__main__":
    main(*[Path(s).resolve() for s in sys.argv[1:]])
