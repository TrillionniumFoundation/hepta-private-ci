"""Post-hoc numerical correction. Snapshot choices frozen before this correction remain unchanged."""
import argparse
from pathlib import Path
import json
import numpy as np

from .field import SIZES,dig,features,directly,rules,require,paired,decide
from .evaluate import acquire,plain,stats,GAP
from ..early_probe_20261228.probe import Probe


def snap(d,t,tolerance=1.e-4):
    if d.shape!=t.shape or d.ndim!=3 or d.shape[1:]!=(77,2) or not len(d):
        raise ValueError('shape')
    q=np.rint(d.astype(float)*40)
    c=np.rint((t.astype(float)+2.5)*.5)
    require(((q>=-40)&(q<=40)&(c>=0)&(c<=2)).all(),'outside grid')
    require((q[:,:,0]==-q[:,:,1]).all() and (c[:,:,0]==c[:,:,1]).all(),'pair')
    dv=(q/40.).astype('<f4')
    dv[dv==0]=0.  # Canonicalize signed zero without changing any score.
    tv=(c*2.-2.5).astype('<f4')
    require(abs(dv-d).max()<=tolerance and abs(tv-t).max()<=tolerance,'excess drift')
    return dv,tv


def analyze(folder,source,report):
    names,text,y=acquire(folder)
    lexical=plain(names,text)
    x=features(text)
    expected=directly(x)
    # Use integer dot products for the abstract rational field. The padding coordinate has zero weight.
    binary=x[:,:-1].astype('<i8')
    targets=[]
    for matrix,scale in zip(rules(),(40,2),strict=True):
        integer=np.rint(matrix[:,:,:-1].reshape(154,-1)*scale).astype('<i8')
        require((matrix[:,:,-1]==0).all(),'padding')
        targets.append(((binary@integer.T).reshape(-1,77,2)/scale).astype('<f4'))
    exact=paired(*expected)
    reference=np.argmax(exact,axis=1)
    hia=Probe()
    checks={}
    for size in SIZES:
        with np.load(source/(size+'.npz'),allow_pickle=False) as a:
            d,t=a['drive'],a['time']
        rec=report['scales'][size]
        require(dig(d)==rec['drive'] and dig(t)==rec['time'],'sealed arrays')
        dq,tq=snap(d,t)
        require(np.array_equal(dq,targets[0]) and np.array_equal(tq,targets[1]),'wrong projected field')
        h=hia.run(dq,tq)
        raw=paired(d,t)
        orig=np.argmax(raw,axis=1)
        changes=orig!=reference
        s=h['scores']
        order,margin=decide(s)
        require(np.array_equal(order[:,0],h['winner']),'rank')
        tie=margin<=GAP
        near=s>=s.max(axis=1,keepdims=True)-GAP
        named=np.argmax(np.where(near,lexical,-np.inf),axis=1)
        confirmed=(~tie)&(s.max(axis=1)>GAP)
        checks[size]=dict(compact_off_grid=int((expected[0]!=targets[0]).sum()),max_compact_off_grid=float(abs(expected[0]-targets[0]).max()),drive=dig(dq),time=dig(tq),scores=dig(s),correct=int((h['winner']==y).sum()),
            hia_vs_compact=int((h['winner']!=reference).sum()),
            hia_vs_compact_stable=int(((h['winner']!=reference)&~tie).sum()),
            hia_vs_f64=int((h['winner']!=h['f64_winner']).sum()),changed_to_compact=int(changes.sum()),
            changed_away=int((changes&(decide(raw)[1]>GAP)).sum()),deferred=int((~confirmed).sum()),
            near=int(tie.sum()),confirmed_correct=int(((h['winner']==y)&confirmed).sum()),
            among_near_name_tiebreak=int((named==y).sum()),
            output=dig(h['winner']),tiebreak=dig(named))
    require(len({v['output'] for v in checks.values()})==1,'cross-scale mismatch')
    return checks


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('data','source','report'):
        p.add_argument(key,type=Path)
    a=p.parse_args()
    print(json.dumps(analyze(a.data,a.source,json.loads(a.report.read_bytes())),indent=2,allow_nan=False))
