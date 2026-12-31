"""Post hoc order counterexample. No change to the two-token weights or their application."""
import sys, json, itertools
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from controls import need,bank,events,tier,Hcsn,Table,DT
from qualify import simple
import model

def grade():
    hist={}
    n=0
    x,y=bank.events(11)
    labels=tier.oracle()
    table=Table(labels)
    a,h=model.load(),Hcsn()
    sole=[]
    hidden=[]
    reference=[]
    source_cert=[]
    for i,j in itertools.combinations(range(11),2):
        rows=np.empty((256,3,32),DT)
        rows[:128,0],rows[:128,1]=x[i],x[j]
        rows[128:,0],rows[128:,1]=x[j],x[i]
        rows[:128,2]=rows[128:,2]=y
        target=np.vstack([labels[j],labels[i]])
        old=table.forward(rows[:,1:])
        z=a.forward(rows,last=True)
        zpos=a.forward(rows,last=True,age_bias=True)
        need(np.array_equal(z[:128],z[128:]))
        b,g=h.state(rows)
        raw=h.dense(b,g)
        idx=b.argmax(axis=1)
        peak=np.arange(11)[None,:]==idx[:,None]
        need(np.array_equal(idx,np.repeat([j,i],128)))
        restore=h.dense(np.where(peak,h.ref[0],h.ref[1]),g)
        src=np.unique(np.sort(b,axis=1),axis=0)
        need(src.shape==(1,11))
        source_cert.append(src[0])
        truth=np.sign(labels[j].astype(int)*labels[i].astype(int))<0
        sole.append(int(truth.any(axis=1).sum()))
        hidden.append(int(truth.sum()))
        for k,v in dict(attention_unordered=z,attention_relative=zpos,hcsn_raw=raw,
                   hcsn_latest_peak=restore,direct_last=old).items():
            hist.setdefault(k,[]).append(v)
        reference.append(target)
        n+=len(rows)
    t=np.vstack(reference)
    results={k:simple(np.vstack(v),t) for k,v in hist.items()}
    need(np.unique(source_cert,axis=0).shape==(1,11))
    need(n==11*10*128 and n-results['attention_unordered']['event_pass']>=sum(sole))
    for name in ('attention_relative','hcsn_latest_peak','direct_last'):
        need(results[name]['event_pass']==n)
    sorted_values=source_cert[0]
    unique=np.unique(sorted_values)
    need(len(unique)==3 and np.sum(sorted_values==unique[0])==9)
    # Independent F64 closed update. Same three fixed drives, no exercise examples.
    b=a0=np.full(3,.5)
    for u in (np.array([0.,.8,0.]),np.array([0.,0.,.8]),np.zeros(3)):
        b,a0=bank.advance(u,b,a0,.35)
    check=6*(b-.375)
    need(np.max(abs(unique-check))<2e-6)
    return dict(posthoc=True,ordered_cases=n,conflicting_unordered_pairs=sum(sole),
                conflicting_shared_bits=sum(hidden),unordered_equal=True,
                info_upper_events=n-sum(sole),boundary_f32=unique.tolist(),boundary_f64=check.tolist(),
                peak_minus_runner_up=float(unique[-1]-unique[-2]),profiles=results)
if __name__=='__main__':
    print(json.dumps(grade(),sort_keys=True,indent=1))
