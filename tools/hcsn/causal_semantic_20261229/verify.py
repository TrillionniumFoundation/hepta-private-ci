"""Independent scalar recurrence, confusion and macro recheck of the release."""
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
from math import isclose
import numpy as np
from lexicon import LABELS, WEIGHT
from model import ROOT, check, SIZES, load_model, sha


def scalar(ids):
    slow,fast,peak=[0.]*4,[0.]*4,[0.]*4
    votes=[0.]*4
    for t,i in enumerate(ids,1):
        for j,amt in enumerate(WEIGHT[i].tolist()):
            votes[j]+=amt
            slow[j]=slow[j]*.92+.08*amt
            fast[j]=fast[j]*.65+.35*amt
            peak[j]=max(peak[j],fast[j]/(1-.65**t))
    def calib(v):
        return [v[0]+.010,v[1]+.005,1.45*v[2]+.002,1.40*v[3]]
    z=calib([.65*s/(1-.92**len(ids))+.35*f for s,f in zip(slow,peak)])
    return dict(analytic=z, first=WEIGHT[ids[0]].tolist(), last=calib(WEIGHT[ids[-1]]),
                votes=votes, constant_fix=[1,0,0,0], blank=[1,0,0,0])


def argmax(v):
    return max(range(4),key=v.__getitem__)


def audit():
    for line in (ROOT/'FREEZE.sha256').read_text().splitlines():
        expected,path=line.split()
        check(sha(ROOT/path)==expected,'changed '+path)
    data=ROOT/'data'
    rows=json.loads((data/'events.json').read_bytes())
    sources=json.loads((data/'sources.json').read_bytes())
    ids=[(r['repo'],r['id']) for r in rows]
    check(set(ids)=={(p,i) for p,s in sources['repositories'].items()
                 for i in s['retained_issue_numbers']} and len(set(ids))==len(ids),'source')
    check(ids==sorted(ids,key=lambda x: hashlib.sha256(('%s#%s'%x).encode()).hexdigest()),'order')
    def read(filename):
        return json.loads((ROOT/'results'/filename).read_bytes())
    run,continuous,choices=map(read,('scores.json','continuous.json','decisions.json'))
    check(run['n']==len(rows) and run['events']==sha(data/'events.json') and
          run['labels']==list(LABELS),'events')
    for size in SIZES:
        _,w=load_model(size)
        check(run['diagnostics'][size]['weight']==hashlib.sha256(w.tobytes()).hexdigest(),'field')
    controls=[scalar(r['events']) for r in rows]
    check(set(controls[0])|set(SIZES)==set(choices)==set(run['metrics']),'arms')
    diff=max(abs(y-z) for r,t in zip(controls,continuous['analytic'],strict=True)
             for y,z in zip(r['analytic'],t,strict=True))
    check(diff<1e-13,'analytical arithmetic')
    for method,out in choices.items():
        check(len(out)==len(rows),'count')
        if method in controls[0]:
            check(out==[argmax(r[method]) for r in controls],method)
        if method in continuous:
            check(out==[argmax(v) for v in continuous[method]],'stored evidence')
        source=defaultdict(lambda: defaultdict(list))
        for r,y in zip(rows,out):
            source[r['repo']][LABELS.index(r['label'])].append(y)
        values=[]
        for p,buckets in source.items():
            mat=[[buckets.get(i,[]).count(j) for j in range(4)] for i in range(4)]
            check(mat==run['metrics'][method]['by_repo'][p]['confusion'],'confusion')
            values.append(sum(v.count(i)/len(v) for i,v in buckets.items())/len(buckets))
        primary=sum(values)/len(values)
        check(isclose(primary,run['metrics'][method]['primary'],abs_tol=1e-14,rel_tol=0),'primary')
        check(sum(LABELS[y]==r['label'] for y,r in zip(out,rows))==
              run['metrics'][method]['correct'],'correct')
    return dict(records=len(rows),sources=len(source),audited_decisions=len(rows)*len(choices),
        max_control_error=diff, coverage=sum(r['events']!=[31] for r in rows),
        recomputed_dense=False)


if __name__=='__main__':
    print(json.dumps(audit(),sort_keys=True,indent=2))
