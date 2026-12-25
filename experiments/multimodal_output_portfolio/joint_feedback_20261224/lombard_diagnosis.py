"""Post-test exploration on the now disclosed first list split only."""
import json
from pathlib import Path
import os

import numpy as np

from lombard_source import digest, save, check
from lombard_blind import collect,initialize,reconstruct,coverage
from lombard_lock import verify


def study():
    verify()
    pre=json.loads(Path("lombard-blind.json").read_bytes())
    final=json.loads(Path("lombard-trial.json").read_bytes())
    check(not final["tests"]["eligible"],"locked test first")
    _,train,*_=initialize()
    raw,ix,rec=collect(Path(os.environ["LOMBARD"]))
    check(coverage(rec)==pre["input"],"same participants")
    *_,y,_,x=reconstruct(train,raw)
    x=x.double().numpy()
    y=y.double().numpy()
    n=len(train)
    m=y[:n].mean(0)
    s=y[:n].std(0)
    # Count each view separately for these descriptive moments only.
    out={}
    def moments(idx):
        a,b=y[idx],x[idx]
        e0=(a-m)/s
        residual=(b-a[:,None])/s
        return dict(n=len(a),target=a.mean(0).tolist(),sd=a.std(0).tolist(),
                    shift=e0.mean(0).tolist(),constant=(e0**2).mean(0).tolist(),
                    hold=(residual**2).mean(0).tolist(),max_abs=np.abs(e0).max(0).tolist(),
                    cross=(residual[:,0]*e0).mean(0).tolist())
    out["train"]=moments(np.arange(n))
    out["paired"]=moments(np.arange(n,len(y)))
    for k in (0,1):
        for style in ("p","l","both"):
            selected=[v for t,v in ix.items() if t[2]==k and (style=="both" or t[1]==style)]
            out[style+str(k)]=moments(n+np.sort(np.concatenate(selected)))
    files=("lombard_diagnosis.py","lombard-blind.json","lombard-trial.json","lombard-lock.json")
    save(Path("lombard-diagnosis.json"),dict(exploratory=True,rows=out,
         sources={k:digest(Path(k)) for k in files}))


if __name__=="__main__":
    study()
