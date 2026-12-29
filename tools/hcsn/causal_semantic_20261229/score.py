"""Score fixed arms on encoded public titles. No fitting in this module."""
import argparse
from collections import Counter, defaultdict
import json
import tempfile
import numpy as np
from model import (ROOT, Native, SIZES, check, load_model, inputs, direct,
                   readout, blank, save, sha, digest)
from lexicon import LABELS, WEIGHT, encode, calibrate
from data.selection import REPOS, CAP

DATA = ROOT/'data'
RESULTS = ROOT/'results'


def prepare():
    check(sha(DATA/'issues.json')=='f1fc6abb20cf1898875dd728e6cef935b742554410a00abd5d975ab44b5f14ad',
          'unrecognized local data')
    local=json.loads((DATA/'issues.json').read_bytes())
    rows=[dict(repo=r['repo'],id=r['id'],label=r['label'],events=encode(r['tokens'])) for r in local]
    save(DATA/'events.json',rows)
    return len(local)-len({tuple(r['tokens']) for r in local})


def load():
    rows=json.loads((DATA/'events.json').read_bytes())
    audit=json.loads((DATA/'sources.json').read_bytes())
    expected={(repo,i) for repo in REPOS for i in audit['repositories'][repo]['retained_issue_numbers']}
    check(len(rows)==len(expected)==audit['total'] and
        {(r['repo'],r['id']) for r in rows}==expected and
        all(set(r)=={'repo','id','label','events'} and r['label'] in LABELS for r in rows) and
        max(Counter((r['repo'],r['label']) for r in rows).values())<=CAP,'sampling')
    return rows


def measure(rows,out):
    y=np.array([LABELS.index(r['label']) for r in rows])
    sources=np.array([r['repo'] for r in rows])
    def local(idx):
        c=np.zeros((4,4),int)
        np.add.at(c,(y[idx],out[idx]),1)
        n=c.sum(axis=1)
        return dict(n=int(c.sum()),correct=int(c.trace()),accuracy=float(c.trace()/c.sum()),
                    represented=n.tolist(),confusion=c.tolist(),
                    macro_recall=float((np.diag(c)[n>0]/n[n>0]).mean()))
    by={r:local(sources==r) for r in sorted(set(sources))}
    return dict(**local(slice(None)), by_repo=by,
                primary=float(np.mean([v['macro_recall'] for v in by.values()])))


def score(rows, folder, use_hia):
    folder.mkdir(exist_ok=True,parents=True)
    seqs=[r['events'] for r in rows]
    x,lens=inputs(seqs)
    n=len(seqs)
    scores={'constant_fix':np.tile([1,0,0,0],(n,1)), 'analytic':direct(x,lens),
            'first':WEIGHT[x[:,0].argmax(1)], 'last':calibrate(WEIGHT[[s[-1] for s in seqs]]),
            'votes':(x.astype('d')@WEIGHT).sum(axis=1)}
    diag={}
    with tempfile.TemporaryDirectory() as tmp:
        op=Native(tmp) if use_hia else None
        for name in SIZES:
            m,w=load_model(name)
            original=digest(m.head)
            keys,state=m.run(x,native=op)
            z=scores[name]=readout(keys,w,lens,op)
            null=readout(keys,blank(m.d),lens,op)
            if name=='compact':
                scores['blank']=null
            check(np.array_equal(scores['blank'],null),'blank changed')
            check(digest(m.head)==original,'readout overwritten')
            dev=abs(z-scores['analytic'])
            diag[name]=dict(head=original,weight=digest(w),body=digest(keys),
                mean_abs=float(dev.mean()),max_abs=float(dev.max()),
                decisions_different=int(np.sum(z.argmax(1)!=scores['analytic'].argmax(1))),
                hia_cumulative=dict(op.report) if op else None)
            print(name,diag[name]['decisions_different'],flush=True)
            del keys,state,m
    predictions={name:z.argmax(1) for name,z in scores.items()}
    strata=defaultdict(Counter)
    for r in rows:
        strata[tuple(r['events'])][r['label']]+=1
    silent=sum(s==[31] for s in seqs)
    out=dict(events=sha(DATA/'events.json'),labels=LABELS,n=n,unique_patterns=len(strata),
             conflicting_patterns=sum(len(c)>1 for c in strata.values()),
             retrospective_pattern_ceiling=sum(max(c.values()) for c in strata.values()),
             silent=silent,silent_rate=silent/n,coverage=1-silent/n,
             by_length=dict(sorted(Counter(map(len,seqs)).items())),
             diagnostics=diag,metrics={k:measure(rows,v) for k,v in predictions.items()})
    save(folder/'scores.json',out)
    save(folder/'decisions.json',{k:v.tolist() for k,v in predictions.items()})
    # Preserve continuous evidence for the four learned projections and direct arithmetic.
    save(folder/'continuous.json',{k:v.tolist() for k,v in scores.items() if k in SIZES or k=='analytic'})
    return out


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--hia',action='store_true')
    p.add_argument('--encode-local',action='store_true')
    p.add_argument('--out',type=__import__('pathlib').Path,required=True)
    args=p.parse_args()
    if args.encode_local:
        print('duplicate normalized titles beyond first',prepare())
    out=score(load(),args.out,args.hia)
    for name,m in out['metrics'].items():
        print(name,m['correct'],m['n'],m['primary'])
