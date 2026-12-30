"""Offline evaluation only. Pairing inspects labels. Inference does not."""
from pathlib import Path
import sys,json
from collections import Counter,defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from run_stem import Offline
from digit_pipeline.pipeline import MODES, check, combine, encode, tag
from digit_pipeline.panel import panel, placement, CONTROLS
from modal_alarm.cell import PulseGate
from modal_alarm.consume import exercise


def partners(meta):
    bins=defaultdict(list)
    for i,(d,s,*_) in enumerate(meta):
        bins[d,s].append(i)
    a,b=sorted(set(r[1] for r in meta))
    flip={}
    for d in range(10):
        for x,y in zip(bins[d,a],bins[d,b],strict=True):
            flip[x]=y
            flip[y]=x
    check(all(flip[flip[i]]==i!=flip[i] for i in range(len(meta))))
    return flip


ARMS={'single':3,'both':6,'five':5,'duplicate':5}


def evaluate(ev,meta,ctl,cell,cache):
    perm=placement(meta,ctl)
    flip=partners(meta)
    report={}
    byarm={k:[] for k in ARMS}
    for i in range(len(meta)):
        ids=[perm[k][i] for k in MODES]
        dual=[flip[j] for j in ids]
        parts={k:ev[j][k] for k,j in zip(MODES,ids,strict=True)}
        ref=combine(parts)
        first=list(parts.values())
        extra=[ev[j][k] for k,j in zip(MODES,dual,strict=True)]
        check(all(x['sensor_sha256']!=y['sensor_sha256'] for x,y in zip(first,extra,strict=True)))
        for arm,t in ARMS.items():
            rows=first+([] if arm=='single' else first if arm=='duplicate' else extra)
            pick=cell.read([r['votes'] for r in rows],t)
            counts=Counter(r['leader'] for r in rows)
            check(pick==next((d for d in range(10) if counts[d]>=t),None))
            if arm in ('single','duplicate'):
                check(pick==ref['views'][ref['selected']]['accepted_digit'])
            if pick is not None and pick not in cache:
                cache[pick]={lang:exercise(pick,lang) for lang in ('en','zh')}
            # Scoring after prediction. Second probes keep each modality's own label.
            labels={meta[j][0] for j in ids+dual}
            check(all(meta[j][0]==meta[k][0] for j,k in zip(ids,dual,strict=True)))
            byarm[arm].append([pick,int(pick is not None and labels=={pick}),int(len(labels)>1)])
    def count(rows):
        n=len(rows)
        good=sum(y for x,y,z in rows)
        reject=sum(x is None for x,y,z in rows)
        return dict(n=n,correct=good,harm=n-good-reject,reject=reject,
                    conflict_accept=sum(z for x,y,z in rows if x is not None))
    for arm,rows in byarm.items():
        detail={}
        for col in (0,1):
            for group in sorted({r[col] for r in meta}):
                detail[str(group)]=count([row for j,row in enumerate(rows) if meta[j][col]==group])
        report[arm]=dict(**count(rows),by_nominal_group=detail,prediction_score_sha256=tag(encode(rows)),
            gains=sum(y>a for (_,y,_),(_,a,_) in zip(rows,byarm['single'],strict=True)),
            losses=sum(y<a for (_,y,_),(_,a,_) in zip(rows,byarm['single'],strict=True)))
    return report


def run(root):
    records,meta=panel(root)
    cache={}
    cell=PulseGate()
    test=[list(range(0,20,2))]*3
    check(cell.read(test,3)==9 and cell.read([[9]*10]*3,3) is None)
    nbad=0
    for vals,t in ((test,True),(test,2),(test+test,3),([[18]*10]*3,3),
                   ([[True]*10]*3,3),([[]]*3,3),(test[:2],3)):
        try:
            cell.read(vals,t)
        except ValueError:
            nbad+=1
    check(nbad==7)
    before=cell.op.calls['gate']
    res={}
    for variant in ('balanced','inherited'):
        model=Offline(variant)
        ev=model.observe(records)
        ctrl={ctl:evaluate(ev,meta,ctl,cell,cache) for ctl in CONTROLS}
        passes={arm:ctrl['aligned'][arm]['correct']>ctrl['aligned']['single']['correct'] and
                all(c[arm]['harm']<=c['single']['harm'] for c in ctrl.values()) for arm in ARMS}
        res[variant]=dict(controls=ctrl,screen=passes,models=model.models)
    gates=cell.op.calls['gate']-before
    check(gates==2*6*500*(50+3*80))
    return dict(results=res,gate_calls=gates,malformed_rejected=nbad,distinct_sessions=2*len(cache),
                transaction_digests=cache,executed=False,external_actions=0,authority='DENY_ALL')


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1))
