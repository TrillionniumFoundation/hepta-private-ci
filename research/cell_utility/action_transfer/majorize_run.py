"""Use prior matrices, keeping their original hidden activation precision."""
from pathlib import Path
import os
import json
import numpy as np
from threadpoolctl import threadpool_info
from .events import prepare,identity,active,frame
from .archive import need,split
from .model import design,SEEDS,WIDTH,clock
from .majorize import solve,eval_rows
from .fit import save
from .score import count


def examine(data,b,w):
    sizes = data["sizes"]
    gold = data["y"]
    n = len(sizes)
    k = w.shape[1]
    start = np.cumsum(sizes)-sizes
    state = np.full(n,k,dtype=np.int32)
    forced = state.copy()
    correct = np.ones(n,bool)
    ranks = correct.copy()
    guess = np.full(len(gold),-1,np.int32)
    known = guess.copy()
    ce = [0.,0.]
    for t in range(max(sizes)):
        ix = np.flatnonzero(sizes>t)
        rows = start[ix]+t
        pos = np.full(len(ix),t)
        y = gold[rows]
        need(min(y)>=0,"known exposed categories")
        for j,(history,out) in enumerate(((state,guess),(forced,known))):
            x = frame(data["x"][rows],pos,history[ix],k)
            z = design(x,b,len(w)>WIDTH+1)@w
            ce[j] += eval_rows(z.astype(np.float64),y)[0]
            out[rows] = z.argmax(axis=1)
            if j:
                ranks[ix] &= (y==0)|(z[:,1:].argmax(axis=1)+1==y)
                history[ix] = y
            else:
                history[ix] = out[rows]
        need(np.all(~correct[ix]|(guess[rows]==known[rows])),"prefix")
        correct[ix] &= guess[rows]==y
    mask = np.ones(n,bool)
    hit = count(data,guess,mask,k)
    reference = count(data,known,mask,k)
    need(hit["complete"]==reference["complete"]==sum(correct),"exact")
    return dict(free=hit,forced=reference,rank=int(sum(ranks)),ce=[v/len(gold) for v in ce])


def run(root):
    need(all(t["num_threads"]==1 for t in threadpool_info()),"single thread")
    folder = root/"train"
    a,classes,_ = prepare(split("train"))
    lock = json.loads((folder/"lock.json").read_bytes())
    need(identity(a["x"],a["y"],a["hashes"],a["sizes"])==lock["input"],"train")
    x,y,groups,_ = active(a,list(range(8)),len(classes))
    test,_,_ = prepare(split("test"),classes)
    old = json.loads((root/"test.json").read_bytes())
    need(identity(test["x"],test["y"],test["hashes"],test["sizes"])==old["holdout"],"test")
    original = old["groups"]["all"]["models"]
    meta = {}
    times = {}
    with np.load(folder/"models.local.npz",allow_pickle=False) as z:
        for seed in SEEDS:
            for kind in ("joint","plain","skip"):
                name = kind+"8_"+str(seed)
                b,w = z[name+"_0"],z[name+"_1"]
                need(identity(b,w)==lock["trained"][name]["digest"],"model")
                baseline = examine(test,b,w)
                need(all(baseline[key]==original[name][k] for key,k in
                         (("free","free"),("forced","given"))),"original actions")
                h,prep = clock(design,x,b,kind!="plain")
                (models,details,clocked),all_ns = clock(solve,h,y,groups)
                times[name] = dict(hidden=prep,updates=clocked,including_last_diagnostic=all_ns)
                panel = {j:dict(digest=identity(v),score=examine(test,b,v)) for j,v in models.items()}
                meta[name] = dict(solver=details,stages=panel,prior=baseline)
                del h
                print(name,[(j,o["score"]["free"]["complete"]) for j,o in panel.items()],flush=True)
    save(root,"majorize.json",meta)
    save(root,"majorize_ns.json",times)


if __name__=="__main__":
    run(Path(os.environ["ARUN"]))
