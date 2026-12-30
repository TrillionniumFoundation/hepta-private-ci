"""Per-operator paired changes, without modifying frozen extraction or scoring."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
import wikisql as W


def replay(path):
    here=W.HERE
    for line in (here/'FROZEN.sha256').read_text().splitlines():
        pin,name=line.split()
        W.need(hashlib.sha256((here/name).read_bytes()).hexdigest()==pin)
    original=W.score
    captured=[]
    def record(pred,labels,ref):
        captured.append((pred,labels))
        return original(pred,labels,ref)
    W.score=record
    try:
        rerun=W.evaluate(path)
    finally:
        W.score=original
    W.need(rerun==json.loads((here/'TEST.json').read_bytes()))
    d=dict(zip(W.MODES,captured,strict=True))
    h,y=d['hia48']
    out={}
    for mode,(r,labels) in d.items():
        W.need(np.array_equal(y,labels))
        a,b=(np.all(pred==y[:,:2],axis=1) for pred in (h,r))
        def counts(mask):
            return np.bincount(y[mask,0],minlength=6)
        gain=counts(a&~b)
        loss=counts(~a&b)
        delta=gain-loss
        out[mode]=dict(gain=gain.tolist(),loss=loss.tolist(),delta=delta.tolist(),primary=bool(delta.min()>=0 and delta.sum()>0),
                       disagreements=int(np.sum((h!=r).any(axis=1))))
    return dict(frozen_replay=True,order=rerun['names'],main_vs=out)


if __name__=='__main__':
    print(json.dumps(replay(Path(sys.argv[1])),indent=1,sort_keys=True))
