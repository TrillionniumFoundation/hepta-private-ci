"""Equal-excerpt decision. Each file contributes exactly one vote."""
import sys,math,json
from pathlib import Path
import numpy as np
from .panel import NAMES5,LAGS,need,fingerprint,DOC

def compare(table,weights):
    out={}
    for k,d in table.items():
        n=len(d)
        drop=math.ceil(.1*n)
        out[k]=dict(mean=float(np.mean(d)),weighted=float(np.average(d,weights=weights)),
            positive=int(np.sum(d>0)),negative=int(np.sum(d<0)),tied=int(np.sum(d==0)),
            median=float(np.median(d)),removed_top_tenth=float(np.mean(np.sort(d)[:-drop])),
            passed=bool(np.mean(d)>0 and (d>0).sum()>=7))
    return out

def judge(folder):
    r=json.loads((folder/'RECORDS.json').read_bytes())
    names=list(r['files'])
    values=list(r['files'].values())
    need(len(values)==13,'selection')
    n=np.array([a['n'] for a in values])
    t=np.array([a['windows'] for a in values])
    whole=np.array([[a['mean'][k] for k in NAMES5]+[a['bigram']] for a in values])
    parts={'book':compare({NAMES5[i]:whole[:,i]-whole[:,1] for i in (0,2,3)},n)}
    allrows=[]
    for a in values:
        b=(folder/a['cases']).read_bytes()
        need(fingerprint(b)==a['case_hash'],'cases')
        d=np.array([json.loads(b)[str(l)] for l in LAGS])
        need(d.shape==(4,a['windows'],3,5) and np.isfinite(d).all(),'array')
        allrows.append(d.mean(axis=1))
    arr=np.stack(allrows)
    details={}
    for i,l in enumerate(LAGS):
        p=arr[:,i]
        gains={NAMES5[k]:p[:,0,k]-p[:,0,1] for k in (0,2,3)}
        gains['wrong']=p[:,1,1]-p[:,0,1]
        gains['absent']=p[:,2,1]-p[:,0,1]
        parts[str(l)]=compare(gains,t)
        details[str(l)]={k:v.tolist() for k,v in gains.items()}
    passed=all(s['passed'] for x in ('book','128','256') for s in parts[x].values())
    return dict(passed=passed,files=names,n=int(n.sum()),windows=int(t.sum()),
       matches=sum(x['match'] for x in values),targets=r['delta']['n'],
       book={k:dict(mean=float(np.mean(whole[:,i])),weighted=float(np.average(whole[:,i],weights=n)))
             for i,k in enumerate((*NAMES5,'bigram'))},comparison=parts,values=details)

if __name__=='__main__':
    print(json.dumps(judge(Path(sys.argv[1]) if len(sys.argv)>1 else DOC),indent=2,allow_nan=False))
