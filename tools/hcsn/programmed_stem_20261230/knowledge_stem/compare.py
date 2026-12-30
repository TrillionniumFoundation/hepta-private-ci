"""Label-aware offline comparison. Run build before opening the data."""
from pathlib import Path
from types import FunctionType
import json,sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from knowledge_stem import direct as D
from digit_pipeline.panel import panel,placement,CONTROLS
from digit_pipeline.pipeline import Record,opt,check,tag,encode,unique,ranked
import audio_v4_inputs as source
from modal_alarm.cell import PulseGate

SPEAKERS=('george','jackson','lucas','nicolas')


def groups():
    result={}
    for s in SPEAKERS:
        names=[]
        for d in range(10):
            key=lambda n:tag(f'hepta-fsdd-subset-v1:2961:{s}:{n}'.encode())
            names.extend(sorted((f'{d}_{s}_{i}.wav' for i in range(50)),key=key)[38:])
        result[s]=names
    check(set(sum(result.values(),[])).isdisjoint(D.audio_cell.names_for('fit')))
    return result


def reserve(root,used):
    pen,yp=D.pen_cell.read_rows(root,'test')
    a=(root/'optdigits.tes').read_bytes()
    check(tag(a)=='6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8')
    grid,yi=opt.sensor(a,1797),opt.labels(a,1797)
    def bins(labels,k):
        rank=lambda i:tag(f'digit-pipeline-v1:{k}:{i}'.encode())
        return [sorted(map(int,np.flatnonzero(labels==d)),key=rank)[50:98] for d in range(10)]
    p,g=bins(yp,'pen'),bins(yi,'optical')
    load=FunctionType(source.load.__code__,{**source.load.__globals__,'groups':groups})
    audio=load(root/'directraw',root/'fsdd/FSDD_RECORDING_PINS.json')
    rows=[]
    meta=[]
    for s,(pcm,lengths,y) in audio.items():
        for w,n,d in zip(pcm,lengths,map(int,y),strict=True):
            ip,ii=p[d].pop(0),g[d].pop(0)
            rows.append(Record(np.rint(50*(pen[ip]+1)),grid[ii],np.rint(w[:n]*32768).astype('<i2')))
            meta.append((d,s,ip,ii))
    check(len(rows)==480 and all(len({r[j] for r in used+meta})==980 for j in (2,3)))
    names=sorted(sum(groups().values(),[]))
    return rows,meta,tag(b''.join((root/'directraw'/n).read_bytes() for n in names))


def tally(pred,meta):
    leaders={k:[unique(row) for row in z] for k,z in pred.items()}
    detail={}
    for k,ls in leaders.items():
        y=[x[0] for x in meta]
        detail[k]=dict(correct=sum(a==b for a,b in zip(y,ls,strict=True)),
            undecided=ls.count(None),per_digit=[sum(a==b==d for a,b in zip(y,ls,strict=True)) for d in range(10)],
            by_group={s:sum(a[0]==b for a,b in zip(meta,ls,strict=True) if a[1]==s)
                      for s in sorted(set(x[1] for x in meta))})
    return detail,leaders


def measure(archive,rows,meta):
    weights=json.loads((HERE/'WEIGHTS.json').read_bytes())
    x={'pen':D.pen(np.stack([r.pen for r in rows])/50.-1),
       'optical':D.optical(np.stack([r.optical for r in rows])),
       'voice':D.voice([r.voice for r in rows])}
    op=PulseGate()
    result={}
    byarm={}
    for arm in D.ARMS:
        scores={k:D.scores(archive,arm,k,v,weights[arm][k]['fingerprint']) for k,v in x.items()}
        ranks={k:[list(ranked(a)) for a in s] for k,s in scores.items()}
        details,leaders=tally(ranks,meta)
        controls={}
        for ctrl in CONTROLS:
            perm=placement(meta,ctrl)
            preds=[]
            for i in range(len(meta)):
                pick=op.read([ranks[k][perm[k][i]] for k in D.MODES],3)
                votes=[leaders[k][perm[k][i]] for k in D.MODES]
                check(pick==(votes[0] if len(set(votes))==1 else None))
                gold={meta[perm[k][i]][0] for k in D.MODES}
                preds.append([pick,int(pick is not None and gold=={pick})])
            n=sum(p is not None for p,_ in preds)
            a=sum(q for _,q in preds)
            controls[ctrl]=dict(correct=a,harm=n-a,reject=len(preds)-n,sha256=tag(encode(preds)))
        result[arm]=dict(sensors=details,controls=controls,rank_digest=tag(encode(ranks)))
        byarm[arm]=leaders
    primary=result['full']
    comparisons={}
    for arm,v in result.items():
        if arm=='full':
            continue
        changes={}
        for k in D.MODES:
            x=byarm['full'][k]
            y=byarm[arm][k]
            changes[k]=dict(gain=sum(a==m[0]!=b for a,b,m in zip(x,y,meta,strict=True)),
                            loss=sum(a!=m[0]==b for a,b,m in zip(x,y,meta,strict=True)),
                            changed=sum(a!=b for a,b in zip(x,y,strict=True)))
        ok=(all(z['gain']>=z['loss'] for z in changes.values()) and
            primary['controls']['aligned']['correct']>v['controls']['aligned']['correct'] and
            all(primary['controls'][k]['harm']<=v['controls'][k]['harm'] for k in CONTROLS))
        comparisons[arm]=dict(passes=ok,changes=changes)
    return dict(n=len(rows),arms=result,compared_to=comparisons,passed=all(v['passes'] for v in comparisons.values()),
                hia_calls=op.op.calls,metadata_digest=tag(encode(meta)))


if __name__=='__main__':
    folder,weights=map(Path,sys.argv[1:])
    a,m=panel(folder)
    b,n,digest=reserve(folder,m)
    print(json.dumps(dict(prior=measure(weights,a,m),reserve=measure(weights,b,n),
        reserve_audio_sha256=digest,external_actions=0,authority='DENY_ALL'),sort_keys=True,indent=1))
