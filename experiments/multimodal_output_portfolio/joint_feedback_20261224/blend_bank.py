"""Counterfactual integer error vectors. No media writer and no export of individual data."""
from pathlib import Path
import sys
import time
import numpy as np
import torch
from anchor_fixed import Replay,ARMS,start
from offer_data import raw
from tower import check,output,file_hash,peak
from tower_directions import read

SPANS=(255,65535,255)


def physics(x):
    # Same two numerical stencils as residual.restore, on the visible coordinates alone.
    image=x[0].reshape(32,32,3).astype(float)
    mask=np.zeros_like(image,bool)
    mask[8:24,8:24]=True
    cross=image.copy()
    f=np.arange(1,17)[:,None,None]/17
    cross[8:24,8:24]=((1-f)*image[7,8:24]+f*image[24,8:24]
        +(1-f.transpose(1,0,2))*image[8:24,7,None]+f.transpose(1,0,2)*image[8:24,24,None])/2
    harm=cross.copy()
    for _ in range(192):
        harm[8:24,8:24]=(harm[7:23,8:24]+harm[9:25,8:24]+harm[8:24,7:23]+harm[8:24,9:25])/4
    yield mask.ravel(),(np.rint(cross).ravel(),np.rint(harm).ravel())
    a=x[1].copy()
    mask=np.zeros_like(a,bool)
    mask[4000:12000]=True
    a[4000:4064]=np.rint(a[3999]*np.arange(64,0,-1)/65)
    a[11936:12000]=np.rint(a[12000]*np.arange(1,65)/65)
    yield mask,(a,x[1])
    frames=x[2].reshape(4,32,32,3)
    mask=np.zeros_like(frames,bool)
    mask[1:3]=True
    mid=frames.copy()
    mid[1]=np.rint((frames[0]*2+frames[3])/3)
    mid[2]=np.rint((frames[0]+frames[3]*2)/3)
    yield mask.ravel(),(frames[[0,0,3,3]].ravel(),mid.ravel())


@torch.no_grad()
def run(store,source,model,dst,phase):
    t=time.monotonic()
    check(phase in ("training","evaluation"),"phase")
    name="blend-bank-"+phase
    meta=store/(name+".json")
    cache=store/(name+".npz")
    check(not meta.exists() and not cache.exists(),"fresh")
    files=["BLEND.md","blend_bank.py","offer_data.py","anchor_fixed.py","tower.py",
           "offer-data-"+phase+".json","tower-budget-"+phase+".json"]
    if phase=="evaluation":
        files.append("blend-training.json")
        m=read(store/files[-1])
        check(m["phase"]=="training" and all(file_hash(store/k)==v for k,v in m["sources"].items()),"frozen")
    o=read(store/("offer-data-"+phase+".json"))
    p=store/("offer-"+phase+".npz")
    check(o["ledger"]==file_hash(p) and all(file_hash(store/k)==v for k,v in o["sources"].items()),"bank")
    with np.load(p,allow_pickle=False) as z:
        table={k:z[k] for k in z.files}
    obj=Replay(store,source,model,dst,phase)
    arrays={}
    text=table["initial"][:,4,0]
    repairs=table["first"][:,16:,0]
    arrays["text"]=np.column_stack((text,repairs))
    arrays["rate"]=table["rate"]
    edits=[0,0,0]
    for j,i in enumerate(obj.ids):
        views=[obj.case(j,k) for k in ARMS]
        states=[start(b,x) for b,x in views]
        old=[np.asarray(u[1],np.int64) for u in raw(obj.ctx,i)[1:]]
        y=obj.ctx.targets(i)
        for k,(mask,sig) in enumerate(physics(old),1):
            s=SPANS[k-1]
            target=np.asarray(y[k][1],np.int64)
            base=old[k-1]
            proposals=[]
            for (b,_),state in zip(views,states,strict=True):
                h=b[0].head(state,k,0).flatten().double()
                proposals.append(torch.round(32767*h if k==2 else 127.5*(1.+h)).numpy().astype(np.int64))
            predicted=np.array(proposals)
            bank=np.vstack((base,predicted,np.where(mask,predicted,base),*sig)).astype(np.int64)
            err=bank-target
            check(np.all(bank[5:,~mask]==base[~mask]) and np.max(abs(err))<=s and
                  np.allclose(1.-np.sum(err[:5]**2,axis=1)/(s*s*len(target)),
                              table["initial"][j,[4,0,1,2,3],k],rtol=0,atol=1.e-13),"original endpoints")
            edits[k-1]+=int(np.count_nonzero(err[0,~mask]))
            # Keep target parity for nearest-even rounding of predicted codes, not residuals.
            arrays[f"d{k}_{j}"]=err.astype(np.int32)
            arrays[f"p{k}_{j}"]=(target&1).astype(np.uint8)
        print("checked",phase,j+1,round(time.monotonic()-t,2),flush=True)
    obj.verify()
    with cache.open("xb") as f:
        np.savez(f,**arrays)
    output(meta,dict(phase=phase,n=8,matched=120,off_mask_errors=edits,cache=file_hash(cache),
                     sources={k:file_hash(store/k) for k in files},seconds=time.monotonic()-t,peak_kib=peak()))


if __name__=="__main__":
    run(*(Path(k) for k in sys.argv[1:5]),sys.argv[5])
