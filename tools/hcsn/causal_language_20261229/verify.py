"""Rebuild mixture likelihoods independently via prefix products in log space."""
import json
from collections import Counter,defaultdict
from math import fsum,exp,log
from pathlib import Path
import hashlib
import numpy as np
from controller import *
from field import Field,SIZES,softmax
from trial import scoring,ROOT


def scalar(seq):
    logmass=[0.]*len(PROFILES)
    for voters,y in seq:
        top=max(logmass)
        w=[exp(a-top) for a in logmass]
        den=fsum(w)
        yield [fsum(w[i]*v[j] for i,v in enumerate(voters))/den for j in range(6)]
        logmass=[e+log(p[y]) for e,p in zip(logmass,voters)]


def verify():
    for row in (ROOT/'FREEZE.sha256').read_text().splitlines():
        h,p=row.split()
        check(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h,p)
    panel=json.loads((ROOT/'evaluation.json').read_bytes())
    results=ROOT/'results'
    report=json.loads((results/'metrics.json').read_bytes())
    audit=json.loads((results/'weight_audit.json').read_bytes())
    with np.load(results/'predictions.npz',allow_pickle=False) as npz:
        truth=npz['labels']
        markers=npz['contexts']
        direct=npz['direct']
        physical=npz['primary']
    buckets=defaultdict(list)
    replays=[]
    repeat=[]
    offset=0
    for name,seq in panel.items():
        obs=Observer()
        grouped=defaultdict(list)
        bucket=tuple((j,y) for _,j,y in seq)
        buckets[bucket].append(name)
        for i,(line,j,y) in enumerate(seq):
            check((markers[offset+i],truth[offset+i])==(j,y),'event alignment')
            repeat.append(bool(grouped[j]))
            voters=obs.predict(j)
            grouped[j].append((i,[voters[k] for k in PROFILES],y))
            obs.reveal(y)
        reconstructed=np.empty((len(seq),6))
        for group in grouped.values():
            probs=scalar([(p,y) for _,p,y in group])
            for (i,_,_),p in zip(group,probs,strict=True):
                reconstructed[i]=p
        replays.extend(reconstructed)
        offset+=len(seq)
    check(offset==len(truth),'event count')
    error=float(np.max(abs(direct-np.array(replays))))
    check(error<1e-12,'independent mixture')
    ties={}
    for name in SIZES:
        f=Field(name)
        i=0
        flips=[]
        unprotected=0.
        raw=[]
        with np.load(results/(name+'.npz'),allow_pickle=False) as snapshot:
            check(np.max(abs(f.original-snapshot['initial']))<1e-5,'initial')
            for source,rows in panel.items():
                f.reset()
                for _,j,y in rows:
                    old=f.W
                    v=f.forecast(j,direct[i])
                    raw.append(v)
                    if v.argmax()!=direct[i].argmax():
                        z=np.sort(direct[i])
                        flips.append(float(z[-1]-z[-2]))
                    if i%37==0:
                        impact=(f.W.astype('d')-old)@f.H.astype('d').T
                        impact[:,j]=0.
                        unprotected=max(unprotected,float(abs(impact).max()))
                    i+=1
                if source==str(snapshot['source']):
                    check(np.max(abs(f.W-snapshot['terminal']))<1e-5,'terminal')
                check(f.inspect()['within_tolerance'],'constraint')
        z=np.array(raw)
        if name=='0.1B':
            check(np.max(abs(z-physical))<1e-6,'primary probability')
        d=scoring(z,truth,report['file_ranges'],np.asarray(repeat))
        check(abs(d['equal_file_nll']-report['metrics'][name]['equal_file_nll'])<1e-6,'metric')
        ties[name]=dict(disagreements=len(flips),largest_direct_margin=max(flips,default=0.),
             sampled_nonaddressed_max=unprotected,stored_disagreements=audit[name]['choices_differ'])
    distinct=[names[0] for sequence,names in buckets.items() if sequence]
    scores={arm:float(np.mean([row['sources'][name]['nll'] for name in distinct]))
               for arm,row in report['metrics'].items()}
    return dict(events=len(truth),expert_mixture_max_error=error,per_scale=ties,distinct=len(distinct),
             repeated_streams=[v for k,v in buckets.items() if k and len(v)>1],unique_file_nll=scores)


if __name__=='__main__':
    print(json.dumps(verify(),indent=2,sort_keys=True))
