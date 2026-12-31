"""Read source identities and targets at the aggregation boundary."""
from pathlib import Path
import json,sys
import numpy as np
from intake import verify,signature
from waveform import need
from corpus import labels
from study import report,decisions,summary


def load(folder,k):
    meta=json.loads((folder/(k+'.json')).read_text())
    with np.load(folder/(k+'.npz'),allow_pickle=False) as f:
        data=dict(f)
    need(meta['signatures']==signature(data))
    return data,meta


def assess(folder):
    verify()
    data,meta=load(folder,'HELD')
    extra,source=load(folder,'OTHER')
    tau=meta['tau']
    need(tau==source['tau'])
    data.update(extra)
    out={}
    def branch(name):
        return {k[len(name)+1:]:v for k,v in data.items() if k.startswith(name+'_')}
    eligibility={k[:-6]:data.pop(k).astype(bool) for k in list(data) if k.endswith('_admit')}
    for name,role in [('same','same'),('held','held'),('noise','held'),('history','history'),
                      ('different',None)]:
        z=branch(name)
        if not z:continue
        if role is not None:
            g,y,i=labels(role)
        else:
            valid=np.setdiff1d(np.arange(120),source['external_source']['missing'])
            g,y=valid//10,valid%10
        need({len(v) for v in z.values()}=={len(y)})
        d=decisions(z,tau)
        out[name]=dict(n=len(y),arms=report(z,y,tau))
        if name=='history':continue
        dest=out[name]
        safe=np.where(eligibility[name],d['joint'],-1)
        dest['live']=dict(eligible=int(eligibility[name].sum()),gate=summary(safe,y))
        dest['by_group']={k:[summary(d[k][g==m],y[g==m]) for m in np.unique(g)]
                          for k in ['old','ordinary','joint']}
        dest['by_digit']=[summary(d['joint'][y==m],y[y==m])for m in range(10)]
        if role=='held':
            dest['zero_to_four']=report({k:v[i<5]for k,v in z.items()},y[i<5],tau)
        def mark(v):return np.where(v<0,2,(v!=y).astype(int))
        dest['transition']={k:np.bincount(mark(d[k])*3+mark(d['joint']),minlength=9).reshape(3,3).tolist()
                            for k in ['old','ordinary','mute','rotate']}
    pair=decisions(branch('pair'),tau)
    out['two_words']=dict(n=len(pair['joint']),live=int(np.sum((pair['joint']>=0)&eligibility['pair'])),false={k:int(np.sum(p>=0))for k,p in pair.items()})
    return out


if __name__=='__main__':
    print(json.dumps(assess(Path(sys.argv[1])),indent=1,sort_keys=True))
