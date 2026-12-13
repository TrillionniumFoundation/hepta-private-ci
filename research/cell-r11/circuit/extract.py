"""Rebuild point predictions. The old sealed totals must hold for every column."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"cell-r10/recursion/route"))
import timeseries as ts
import numpy as np
import json,gzip,hashlib,struct
def extract(v,name):
    x,y=ts.features(v)
    series=[]
    check=[]
    for ep,(train,cal,audit) in enumerate(ts.schedule(len(x))):
        if len(set(y[train]))<2:
            raise ValueError(name)
        seed=int(ts.sha(f"route:{name}:{ep}".encode())[:8],16)
        ab=np.r_[cal,audit]
        scale=ts.StandardScaler()
        A,B=scale.fit_transform(x[train]),scale.transform(x[ab])
        preds=[ts.model(j,seed).fit(A,y[train]).predict(B) for j in ts.ACTIONS]
        hit=(np.stack(preds)==y[ab])
        check.append([*hit[:,:len(cal)].sum(axis=1), *hit[:,len(cal):].sum(axis=1)])
        # Each byte stores 6 pre-outcome decisions, the previous sign and the future answer.
        tokens=np.array([sum(int(p[t])<<j for j,p in enumerate(preds)) + int(y[i-1])*64 + int(y[i])*128
                         for t,i in enumerate(ab)],dtype='u1')
        # A causal seasonal dictionary fitted entirely before this pair of windows.
        # It predicts the sign from the same phase, using only training data for selection.
        series.append([len(cal),tokens.tobytes().hex(),y[train].astype('u1').tobytes().hex(),int(cal[0]-train[-1]-1)])
    return series, check

def save(name,data):
    buf=gzip.compress(json.dumps(data,separators=(',',':')).encode(),mtime=0)
    (HERE/(name+'.json.gz')).write_bytes(buf)
    print(name,len(data),len(buf),hashlib.sha256(buf).hexdigest(),flush=True)

def main(root):
    table=ts.read(ts.ROUTE/'episodes.csv.gz')
    specs=[m.split() for m in (ts.ROUTE/'series.txt').read_text().splitlines()]
    ts.fetch_chrono(root,["csv/"+m[0]+".csv" for m in specs])
    out=[]
    for i,row in enumerate(specs):
        meta,v=ts.series(root,row)
        windows,check=extract(v,row[0])
        for j,hit in enumerate(check):
            truth=table[i*6+j]
            assert truth['project']==row[0] and all(z==int(truth[k])for z,k in zip(hit,ts.COLUMNS[8:],strict=True))
        out.append([meta[1],meta[2],windows])
    save('route',out)

if __name__=='__main__':
    main(Path(sys.argv[1]))
