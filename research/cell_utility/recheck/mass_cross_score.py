"""Reopen fixed actions, then use disjoint public label groups."""
import json
import sys
from pathlib import Path
import numpy as np
from .mass_inputs import panel,checked,need,code,D,N
from .mass_menu import features
from .mass_cross import make,extension,archive,guarded
from .mass_score import decision

BOUND = {
    "P": "1eebcc027f9c3599b161c2bf44fa360b88c3edbb521af075fa9300e2d8f360d7",
    "R": "502de3e051431ed45bf3293c58974bfcf20964d28cbb76ca56c38fd285955ca7",
    "R+": "4458b5cd6485eda49e4b23078568a955130ef80e417b27a75fd2ea5beb103ffc",
    "B": "34f9ce67124b73e1ca56293579675815349bc2eecbdf290b208435e529050c6a",
    "B+": "d8b2f1750eba69c7392ddad9c00629ef238bcea4e8d00f883ee021434d328013"
}


def truth(root):
    p = checked(root,"panel")
    all_ids = {str(i) for group in p["ids"].values() for i,_ in group}
    labels,langs,_ = panel(root,True)
    yield "one",labels[D:],p["normalized"]
    for name,doc in [("two",features(root,"v")[1]["second"]),
                     ("three",extension(root,"t")[1]),("four",extension(root,"f")[1])]:
        ids = {str(i) for i,_ in doc["selection"]}
        need(len(ids)==len(doc["selection"]) and not ids&all_ids,"independent ids")
        all_ids |= ids
        flags = doc["all_prior"] if name=="two" else doc["normalized"]
        yield name,np.repeat([k for _,k in doc["selection"]],10),flags


def group(h,k):
    change = h.astype(int)-k
    d = change[:,4:].sum(1)
    return dict(by_lang=change.sum(0).tolist(),wins=int((change[:,4:]>0).sum()),
                losses=int((change[:,4:]<0).sum()),hist=np.bincount(d+6,minlength=13).tolist())


def block(acts,labels,keep):
    hits = {k:((a==labels)&keep).reshape(-1,10) for k,a in acts.items()}
    rows = {}
    for k,h in hits.items():
        rows[k] = dict(old=int(h[:,:4].sum()),new=int(h[:,4:].sum()),lang=h.sum(0).tolist())
    contrasts = [(k+"+",k) for k in ("R","B","Q","H","S1","S16","S256","S4096")]
    contrasts += [("H+",k) for k in ("P","R+","B+","Q+","reverse+")]
    pairs = {a+" vs "+b:group(hits[a],hits[b]) for a,b in contrasts}
    need(np.array_equal(hits["H+"],hits["reverse+"]),"same solution")
    return dict(n=keep.reshape(-1,10).sum(0).tolist(),rows=rows,pairs=pairs)


def exit_check(acts,y,sets):
    out = {}
    parent = acts["P"]
    for j,(ix,t) in sets.items():
        s = "mask"+str(j)
        proposal,active = acts[s],acts[s+"+"]
        stale = guarded(proposal,parent,sets[7][1])
        absent = ~np.isin(y,t)
        need(np.array_equal((active==y)[absent],(parent==y)[absent]),"unknown label")
        need(np.array_equal(active,guarded(proposal,parent,t)),"current support")
        out[j] = [len(t),len(np.unique(t)),int(absent.sum()),int((active!=stale).sum()),
                  int((absent&(stale!=y)&(parent==y)).sum()),
                  int((absent&(stale==y)&(parent!=y)).sum())]
    return out


def evaluate(root):
    locked = json.loads(Path(__file__).with_name("mass_cross.json").read_bytes())
    check,pred = make(root)
    need(check["stamps"]==locked["stamps"],"action lock")
    for k,d in BOUND.items():
        need(decision(pred[k][-1])==d,"upstream "+k)
    _,_,sets,_ = archive(root)
    output = {"old_changed":{k:int((a[0]!=pred["P"][0]).sum()) for k,a in pred.items()}}
    for j,(name,y,flag) in enumerate(truth(root),1):
        acts = {k:a[j] for k,a in pred.items()}
        clean = np.array([k=="0" for k in flag])
        need(y.shape==clean.shape and np.all(np.ptp(y.reshape(-1,10),axis=1)==0),"groups")
        output[name] = dict(all=block(acts,y,np.ones_like(clean)),clean=block(acts,y,clean),
                            withdrawal=exit_check(acts,y,sets))
    return output


if __name__=="__main__":
    print(code(evaluate(sys.argv[1])))
