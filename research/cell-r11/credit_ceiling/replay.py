"""Reconstruct pre-outcome expert disagreements and score all archived trajectories."""
from pathlib import Path
import os
for key in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS"):
    os.environ[key]="1"
import csv,gzip,hashlib,json
import numpy as np

ROOT=Path(__file__).resolve().parent.parent/"circuit"
PERIODS=(1,2,3,4,6,7,12,24,48,52)
MODES=("reset","meta","per_window","pooled","last")
PANELS=("route","hour49","hour97","hour193")


def cast(v,weight,major):
    scalar=(v*weight).sum(-1)
    return np.where(abs(scalar)<=1.e-13*weight.sum(-1),major,np.sign(scalar)).astype(np.int16)


def votes(w):
    """Independent loop over clocks, prefix sums over payoff. All signs are -1 or +1."""
    n,blob,hist,gap=w
    train=np.frombuffer(bytes.fromhex(hist),"u1").astype(int)*2-1
    raw=np.frombuffer(bytes.fromhex(blob),"u1").astype(int)
    y=(raw>>7)*2-1
    old=((raw>>6)&1)*2-1
    assert np.array_equal(old[1:],y[:-1])
    if gap==0: assert train[-1]==old[0]
    base=((raw[:,None]>>np.arange(6))&1)*2-1
    majority=np.where(base.sum(1)==0,base[:,-1],np.sign(base.sum(1)))
    ctx=(majority+1)//2+(old+1)
    x=np.empty((len(raw),16),int)
    x[:,:6]=base
    # For period p, retrieve the running sum in the same phase before this point.
    past=np.r_[train,np.zeros(gap,int),y]
    for k,p in enumerate(PERIODS,6):
        bins=np.zeros((len(past)+1,p),int)
        bins[1+np.arange(len(past)),np.arange(len(past))%p]=past
        s=bins.cumsum(0)
        r=np.arange(len(raw))+len(train)+gap
        m=s[r,r%p]
        x[:,k]=np.where(m==0,majority,np.sign(m))
    # Shift every contribution before computing each rule.
    score=(x==y[:,None]).astype(int)
    cum=np.vstack([np.zeros(16,int),score.cumsum(0)])
    t=np.arange(n,len(raw))
    m=np.arange(len(raw))<t[:,None]
    same=(ctx[None,:]==ctx[t,None])&m
    def ratio(a,b):
        return a/b[:,None]
    raw_score=np.stack([ratio(cum[t],t),ratio(cum[t]-cum[np.maximum(t-32,0)],np.minimum(t,32)),
                    ratio(cum[t]+2*(same@score),t+2*same.sum(1)),np.broadcast_to(cum[n]/n,(len(t),16))])
    exp=np.exp((raw_score-raw_score.max(axis=2,keepdims=True))[:,None]*np.array([2,8,32])[None,:,None,None])
    wt=exp.reshape(12,len(t),16)*np.array([5]*6+[3]*10)
    v=cast(x[t][None],wt,majority[t]).T
    pick=np.array([np.argmax(raw_score[k],axis=1) for k in range(4)]).T
    hard=x[t[:,None],pick]
    return y[t],majority[t],v,hard,ctx[t]


def materialize(tag):
    data=json.loads(gzip.decompress((ROOT/f"{tag}.json.gz").read_bytes()))
    ref=list(csv.DictReader((ROOT/f"{tag}.credit.csv").open()))
    first=list(csv.DictReader((ROOT/f"{tag}.csv").open()))
    logs=[]; all_curves=[]; series=[]
    for row,(group,name,windows) in enumerate(data):
        stats=np.zeros((5,12))
        cumulative=np.zeros(12,int)
        pooled=0
        inherited=np.zeros(4,int)
        for g,wind in enumerate(windows):
            y,major,v,hard,ctx=votes(wind)
            n=len(y)
            active=v.min(1)!=v.max(1)
            count=int(active.sum())
            weights=np.exp(8*(stats-stats.max(1,keepdims=True)))
            act=cast(v[:,None,:],weights[None],major[:,None])
            refrow=ref[len(logs)]
            hrow=first[len(logs)]
            assert refrow["series"]==hrow["series"]==name and int(refrow["window"])==g+1
            assert int(refrow["n"])==n and int(refrow["opportunities"])==count
            h=(act==y[:,None]).sum(0)
            altered=(act!=act[:,0,None]).sum(0)
            assert np.array_equal(h,[int(refrow[x]) for x in MODES])
            assert np.array_equal(altered,[int(refrow["changed_"+x]) for x in MODES])
            hi=(hard==y[:,None]).sum(0)
            sel=int(inherited.argmax())
            assert np.array_equal(hi,[int(hrow[k])for k in ["cumulative","recent","context","gate_only"]])
            assert sel==int(hrow["author"]) and hi[sel]==int(hrow["inherited"])
            inherited+=hi*1000000//n
            for t in np.where(active)[0]:
                logs_for_t=[row,g+1,t,n,int(y[t]),major[t],ctx[t],*v[t],*act[t]]
                all_curves.append(logs_for_t)
            diff=(v==y[:,None]).sum(0)-h[0]
            assert abs(diff).max()<=count
            logs.append([row,g+1,n,count,pooled,*cumulative,*diff,*h,*hi,sel,hi[sel]])
            stats[1]+=diff/n
            stats[2]+=diff/max(1,count)
            cumulative+=diff
            pooled+=count
            stats[3]=cumulative/max(1,pooled)
            stats[4]=diff/max(1,count)
        series.append([group,name])
    assert len(ref)==len(first)==len(logs)
    return np.asarray(logs,dtype=int),np.asarray(all_curves,dtype=int),series


def archive():
    result={}
    for tag in PANELS:
        l,a,s=materialize(tag)
        result[tag+"_w"]=l;result[tag+"_p"]=a;result[tag+"_s"]=np.array(s)
        print(tag,len(s),len(l),l[:,2].sum(),len(a),flush=True)
    np.savez_compressed("decisions.npz",**result)


def load(tag):
    db=np.load("decisions.npz",allow_pickle=False)
    return db[tag+"_w"],db[tag+"_p"],db[tag+"_s"]

if __name__=="__main__":archive()
