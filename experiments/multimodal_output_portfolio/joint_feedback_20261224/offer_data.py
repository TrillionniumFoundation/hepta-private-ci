"""Bind actual four-model, two-step conditional offers without exporting any individual scores."""
from pathlib import Path
from hashlib import sha256
import inspect
import sys
import time

import numpy as np
import torch

from anchor_fixed import Replay,ARMS,integer,start,next_state
from hard_paths import hard
from join_hard import readout
from offer_words import text_options
from prepare import bound
from tower import ROOT,TRAIN,output,check,file_hash,peak
from tower_directions import read

MODES=np.asarray(list(range(4))*4+[0,0])
LEXICON="91ce5bec81b45a10e37054fba2946959e3b0ccdffa9229a0f9c918d96d0bb735"


def raw(ctx,i):
    import neural_media_codecs as codec
    def fetch(x):
        a=ctx.bank/x["name"]
        check(ctx.bank.resolve() in a.resolve().parents,"input scope")
        return bound(a.read_bytes(),x["sha256"])
    return [codec.decode(k,fetch(a)) for k,a in enumerate(ctx.records[i]["inputs"])]


def offers(obj,j,words):
    import neural_media_codecs as codec
    i=obj.ids[j]
    initial=np.empty((5,4))
    first=np.empty((18,2))
    last=np.empty((18,2,18,2))
    signal=np.empty_like(first)
    models=[obj.case(j,key) for key in ARMS]
    states=[start(b,x) for b,x in models]
    inp=raw(obj.ctx,i)
    draft=bytes(inp[0][1])
    opts,_=text_options(draft,[u for v,u in words.items() if v!=i])
    recipes=[codec.decode(0,item) for item in opts[1:]]
    check(all(r[0] for r in inp+recipes) and draft.count(95)>0, "valid inputs")
    rate=draft.count(95)/len(draft)
    y=obj.ctx.targets(i)
    law=np.empty((4,9,5))
    for a,(b,x) in enumerate(models):
        law[a,0]=integer(b,states[a])
        for k in range(4):
            initial[a,k]=readout(k,b[0].head(states[a],k,0),y[k],False)[0]
    for k in range(4):
        initial[4,k]=float(codec.quality(k,inp[k],y[k]))
    def pick(states,action,side,need):
        if action>=16:
            out=recipes[action-16]
            return float(codec.quality(0,out,y[0])),codec.feedback(0,out) if need else None
        a,k=divmod(action,4)
        h=models[a][0][0].head(states[a],k,2*side-1)
        return readout(k,h,y[k],need)[:2]
    for a,k in enumerate(MODES.tolist()):
        for side in range(2):
            first[a,side],f=pick(states,a,side,True)
            signal[a,side]=sum(v*v for v in f[:15])/15
            # Same observed summary for every possible next provider; no access to future signs.
            kids=[next_state(b,x,k,f) for (b,_),x in zip(models,states,strict=True)]
            if a<16:
                h=a//4
                law[h,1+2*k+side]=integer(models[h][0],kids[h])
            for u in range(18):
                for v in range(2):
                    last[a,side,u,v]=pick(kids,u,v,False)[0]
    for a,(b,x) in enumerate(models):
        _,old,q=hard(b,x,y)
        copy=np.tile(initial[a],(73,1))
        for t in range(8):
            ix=1+t
            k=t//2
            copy[ix,k]=first[4*a+k,t%2]
            for d in range(8):
                loc=8*ix+1+d
                copy[loc]=copy[ix]
                copy[loc,d//2]=last[4*a+k,t%2,4*a+d//2,d%2]
        check(np.array_equal(law[a],old) and np.array_equal(q,copy),"single provider")
    check(np.array_equal(first[16:,0],first[16:,1]) and
          np.array_equal(last[16:,0],last[16:,1]),"deterministic dictionary")
    return initial,first,last,rate,signal


@torch.no_grad()
def run(store,source,model,dst,phase):
    start_time=time.monotonic()
    check(phase in ("training","evaluation"),"phase")
    path=store/("offer-"+phase+".npz")
    out=store/("offer-data-"+phase+".json")
    check(not path.exists() and not out.exists(),"fresh")
    files=["OFFER.md","offer_words.py","offer_data.py","anchor_fixed.py","hard_paths.py",
           "tower-budget-"+phase+".json","join_hard.py","tower.py","governed.json"]
    if phase=="evaluation":
        files.append("offer-training.json")
        train=read(store/files[-1])
        check(train["phase"]=="training" and all(file_hash(ROOT/k)==v for k,v in train["sources"].items()),
              "frozen menu")
    check(sha256(inspect.getsource(text_options).encode()).hexdigest()==LEXICON,"vocabulary function")
    obj=Replay(store,source,model,dst,phase)
    words={i:bytes(obj.ctx.targets(i)[0][1]) for i in TRAIN}
    rows=[]
    for j in range(8):
        rows.append(offers(obj,j,words))
        print("priced",phase,j+1,round(time.monotonic()-start_time,2),peak(),flush=True)
    obj.verify()
    table={k:np.array(v) for k,v in zip(("initial","first","last","rate","signal"),zip(*rows),strict=True)}
    check(all(np.isfinite(x).all() for x in table.values()),"numeric data")
    with path.open("xb") as f:
        np.savez(f,**table)
    output(out,dict(n=8,phase=phase,ledger=file_hash(path),lexical=LEXICON,law_rows=8*4*9,
                    shapes={k:list(v.shape) for k,v in table.items()},endpoints=8*4*73,
                    peak_kib=peak(),seconds=time.monotonic()-start_time,sources={k:file_hash(ROOT/k) for k in files}))


if __name__=="__main__":
    run(*(Path(k) for k in sys.argv[1:5]),sys.argv[5])
