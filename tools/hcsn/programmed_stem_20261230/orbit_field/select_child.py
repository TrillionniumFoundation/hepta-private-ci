"""Compare fixed model identities on reused and withheld pairings."""
from pathlib import Path
import itertools,json,sys
from fractions import Fraction
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from knowledge_stem import compare as C
from knowledge_stem.direct import MODES,require
from orbit_field import edit
from digit_pipeline.pipeline import ranked,tag,encode,unique,Record,opt
from digit_pipeline.panel import placement,CONTROLS
from modal_alarm.cell import PulseGate

PARENT='pen_base+optical_base+voice_base'
TARGET=json.loads((HERE/'WEIGHTS.json').read_text())


def target_ids():
    return ['+'.join(keys) for keys in itertools.product(*[
        sorted(k for k in TARGET if k.startswith(mode+'_')) for mode in MODES])]


def observe(root,rows,names):
    drive={'pen':C.D.pen(np.stack([r.pen for r in rows])/50.-1),
           'optical':C.D.optical(np.stack([r.optical for r in rows])),
           'voice':C.D.voice([r.voice for r in rows])}
    h={k:C.D.field(x,'full') for k,x in drive.items()}
    ranks={}
    for key in sorted({k for name in names for k in name.split('+')}):
        score=edit.predict(root,key,h[key.split('_')[0]],TARGET)
        ranks[key]=[list(ranked(a)) for a in score]
    return ranks


def measure(ranks,meta,name,op=None):
    selected=dict(zip(MODES,name.split('+'),strict=True))
    bymode={k:ranks[v] for k,v in selected.items()}
    top={k:[unique(row) for row in a] for k,a in bymode.items()}
    score={k:sum(z==m[0] for z,m in zip(v,meta,strict=True)) for k,v in top.items()}
    controls={}
    for ctrl in CONTROLS:
        perm=placement(meta,ctrl)
        predictions=[]
        for i in range(len(meta)):
            digits=[top[k][perm[k][i]] for k in MODES]
            pick=digits[0] if len(set(digits))==1 else None
            if op is not None:
                require(pick==op.read([bymode[k][perm[k][i]] for k in MODES],3))
            true={meta[perm[k][i]][0] for k in MODES}
            predictions.append([pick,int(pick is not None and true=={pick})])
        good=sum(ok for _,ok in predictions)
        harms=sum(x is not None for x,_ in predictions)-good
        controls[ctrl]=dict(correct=good,harm=harms,sha256=tag(encode(predictions)))
    return dict(n=len(meta),sensors=score,controls=controls,aligned=controls['aligned']['correct'],
                harm=sum(v['harm'] for v in controls.values()),worst=max(v['harm'] for v in controls.values()),
                rank_digest=tag(encode(bymode)))


def delta(x,p):
    a=x['aligned']-p['aligned']
    h=x['harm']-p['harm']
    local={k:x['controls'][k]['harm']-p['controls'][k]['harm'] for k in CONTROLS}
    sensors={k:x['sensors'][k]-p['sensors'][k] for k in MODES}
    ok=a>0 and max(local.values())<=0 and min(sensors.values())>=0
    return dict(gain=a,extra_harm=h,panel_change=local,sensor_change=sensors,passed=ok,
                score=str(Fraction(a-9*h,p['n'])))


def choose(data,weights):
    a,m=C.panel(data)
    b,n,_=C.reserve(data,m)
    previous=json.loads((HERE.parent/'knowledge_stem/COMPARISON.json').read_bytes())
    names=target_ids()
    require(len(names)==24 and PARENT in names)
    pages={}
    for key,rows,meta in (('prior',a,m),('reserve',b,n)):
        ranks=observe(weights,rows,names)
        out={name:measure(ranks,meta,name) for name in names}
        ref=previous[key]['arms']['full']
        require(out[PARENT]['rank_digest']==ref['rank_digest'])
        for c in CONTROLS:
            require(out[PARENT]['controls'][c]['sha256']==ref['controls'][c]['sha256'])
        pages[key]=out
    scores={}
    for name in names:
        diffs=[delta(p[name],p[PARENT]) for p in pages.values()]
        scores[name]=dict(minimum=str(min(Fraction(d['score']) for d in diffs)),
                          rows=sum(TARGET[k]['shape'][0] for k in name.split('+')),
                          strict=all(d['passed'] for d in diffs),change=diffs)
    valid=[k for k in names if scores[k]['strict']]
    pool=valid or [n for n in names if n!=PARENT]
    pick=min(pool,key=lambda k:(-Fraction(scores[k]['minimum']),scores[k]['rows'],k))
    lock=dict(chosen=pick,parent=PARENT,strict=bool(valid),count=len(valid),
              weights=tag((HERE/'WEIGHTS.json').read_bytes()),implementation=tag(Path(__file__).read_bytes()))
    return dict(lock=lock,measured=pages,comparison=scores,external_actions=0,authority='DENY_ALL')


if __name__=='__main__':
    print(json.dumps(choose(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
