"""Optional wider prior-ratio gate, evaluated separately from the locked comparison."""
from pathlib import Path
import sys,hashlib,json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from orbit_check import read,check

def joined(o,r):
    if r is None:return True
    good=sum(max(z,0)for z in o)
    bad=sum(max(-z,0)for z in o)
    return bad==0 if r==0 else good>=r*bad

def predict_with_ratio(impl,x,ratios=(2,4,8,16,0)):
    """0 means arbitrary profile weights. Each positive r is a maximum prior ratio."""
    check(all(type(k)is int and(k==0 or k>=1)for k in ratios))
    q,which,_=impl.run(x,controls=True)
    out=dict(q)
    for k in ratios:out[str(k)]=q['parent'].copy()
    rows=impl.permutations(x.shape[1])
    for i in np.flatnonzero(which['mirror']>=0):
        j=which['mirror'][i]
        r=x[i];s=r[rows[j]]
        neg,pos=(r,s)if q['parent'][i]<0 else(s,r)
        p,m=impl._integer(neg)
        u,v=impl._integer(pos)
        gains=[a-b-c+d for a,b,c,d in zip(p,m,u,v)]
        check(8*sum(gains)>sum(m)+sum(u))
        for k in ratios:
            if joined(gains,k):out[str(k)][i]*=-1
    return out

def main(root,out):
    o,d,_=read(root)
    seed=442115772
    count=16384
    data=d.draw(np.random.default_rng(seed),count)
    result={}
    for n in (32,96):
        ids,x=d.rows(data,n)
        for i in range(0,len(x),512):
            row=predict_with_ratio(o,x[i:i+512])
            for k,v in row.items():
                if k not in result:result[k]=np.zeros((count,2),'i1')
                result[k][ids[i//2:(i+len(v))//2]]=v.reshape(-1,2)
    y=data[-1][:,None]*np.array([1,-1])
    before=result['parent']==y
    stats={}
    static=np.isin(data[0],[0,1,6,7,12,13])
    for k,v in result.items():
        check(np.all(abs(v)==1))
        diff=(v==y).astype(int)-before.astype(int)
        def tally(mask):
            return [int(mask.sum()*2),int((diff[mask]==1).sum()),int((diff[mask]==-1).sum())]
        stats[k]=dict(static=tally(static),dynamic=tally(~static))
    report=dict(seed=seed,pairs=count,stats=stats)
    raw=(json.dumps(report,sort_keys=True,indent=2)+'\n').encode()
    target=Path(out)
    target.mkdir(exist_ok=True)
    (target/'orbit_robust.json').write_bytes(raw)
    print(hashlib.sha256(raw).hexdigest(),report)

if __name__=='__main__':main(*sys.argv[1:])
