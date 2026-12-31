"""Matched input histories, conditional drift, and complete-state TTL collisions."""
from pathlib import Path
from hashlib import sha256
import json,sys,unittest,io
import numpy as np
if __name__=='__main__':
    sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from tools.hcsn.leased_stem_20261230 import task as t,test_profile
from tools.hcsn.replayed_feature_edit_20261230 import qualify_guard,test_editor

def need(x,msg='witness'):
    if not x:
        raise ValueError(msg)

def history(m,inputs,gaps):
    state=None
    for v,g in zip(inputs,gaps,strict=True):
        out,state,key=m.step(v,state,elapsed=g)
    return out,state,key

def same(z):
    out,state,key=z
    return (state.core_id,state.cursor,state.physical_time,state.receipt,state.receipt_cursor,
        state.boundary.tobytes(),state.ready.tobytes(),state.memory.tobytes(),out.tobytes(),key.tobytes())

def ttl(m):
    cases=[]
    for s in (-1,1):
        for a,b,limit in [([0.,200000.,400000.],[200000.,0.,400000.],500000.),
                         ([0.,2.**-70],[2.**-70,0.],2.**-71)]:
            inputs=np.zeros((len(a),32))
            inputs[0,0]=s
            u,v=[history(m,inputs,gaps) for gaps in [a,b]]
            age=[sum(k[1:]) for k in (a,b)]
            need(age[0]>=limit>age[1])
            cases.append(dict(sign=s,ttl=limit,ages=age,same=same(u)==same(v),
                        max_diff=float(abs(u[1].memory-v[1].memory).max())))
    return cases

def panel(m,low,bit):
    groups={}
    # Final query and all nuisance coordinates are identical within each triplet.
    for name in ('frozen','standard','burst','expired'):
        for conflicting in (False,True):
            right=np.zeros(4,dtype=int)
            missed=np.zeros(4,dtype=int)
            n=0
            for gap in [0,1,4,16,64]:
                for trial in range(3):
                    num=gap+2+int(conflicting)
                    seed=271828+gap*5+trial
                    x=np.random.default_rng(seed).uniform(-.15,.15,(num,32))
                    x[:,0]=0.
                    x[-1]=0.
                    gaps=np.ones(num)
                    if name=='frozen':
                        gaps[:]=0.
                    if name=='burst':
                        gaps[:]=.03125
                        gaps[0]=50.
                    if name=='expired':
                        gaps[-1]=400000.
                    for s in [-1,0,1]:
                        x[0,0]=-s if conflicting else s
                        if conflicting:
                            x[1,0]=s
                        answer={0:2,-1:0,1:1}[s]
                        now,state,key=history(m,x,gaps)
                        y=low.readout.astype(float)@key
                        exact,record,features=history(bit,x,gaps)
                        need(now[:20].tobytes()==exact[:20].tobytes() and now[24:].tobytes()==exact[24:].tobytes())
                        need(key[:-3].tobytes()==features[:-3].tobytes())
                        got=[int(np.argmax(o[20:24])) for o in [now,y,exact]]+[t.exact_baseline(list(zip(x,gaps)))]
                        right+=np.array(got)==answer
                        missed+=np.array(got)==2
                        n+=1
            groups[name+('_opposed' if conflicting else '_plain')]=dict(n=n,correct=right.tolist(),abstain=missed.tolist())
    return groups

def vanishing(m):
    ans=[]
    x=np.zeros((1025,32))
    for i in range(1,32):
        x[:,i]=.13*np.sin((i+2)*np.arange(1,1026)*.721)
    for mode in ['zero','late']:
        states=[None]*3
        first=None
        for k,row in enumerate(x):
            g=0. if mode=='zero' else (1. if k<1024 else 400000.)
            last=[]
            for j,sign in enumerate([-1,0,1]):
                event=row.copy()
                event[0]=sign if k==0 else 0.
                y=m.step(event,states[j],elapsed=g)
                states[j]=y[1]
                last.append(y)
            if first is None and len({same(z) for z in last})==1:
                first=k
        ans.append(dict(mode=mode,first=first,equal_at_end=len({same(z) for z in last})==1,
                  max_diff=float(np.ptp(np.stack([z[2] for z in last]),axis=0).max())))
    return ans

def clock_pair(m):
    # Same total time, same event index of receipt. Five ticks at opposite ends.
    x=np.zeros((1025,32))
    for i in range(1,32):
        x[:1024,i]=.13*np.sin((i+2)*np.arange(1,1025)*.721)
    x=np.vstack((x,x))
    x[1025,0]=1.
    def case(idx):
        gaps=np.zeros(2050)
        gaps[idx]=5.
        return history(m,x,gaps)
    a,b=case(1024),case(2049)
    return dict(ages=[0,5],ttl=3,sign=1,same=same(a)==same(b),total=a[1].physical_time,
        receipt_cursor=a[1].receipt_cursor,max_diff=float(abs(a[1].memory-b[1].memory).max()))

def run():
    suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(m) for m in (test_profile,test_editor))
    report=unittest.TextTestRunner(stream=io.StringIO()).run(suite)
    need(report.wasSuccessful() and not report.skipped)
    results=qualify_guard.qualify()
    prev=json.loads(Path(qualify_guard.__file__).with_name('GUARD_QUALIFICATION.json').read_bytes())
    vals={k:v['observed_diagnostic_max_abs_drift'] for k,v in results['cases'].items()}
    need(all(abs(d-prev['cases'][k]['observed_diagnostic_max_abs_drift'])<1e-11 for k,d in vals.items()))
    m=t.authored_seed()
    low=t.candidate_from_knowledge(m)
    exact=t.candidate_with_exact_memory(m)
    need(m.core_id==low.core_id and exact.core_id!=m.core_id)
    return dict(tests=report.testsRun,drift=vals,rate_min=float(min(m.rates)),boundaries=list(m.initial().boundary.shape),
       short=clock_pair(exact),ttl=dict(theta=ttl(m),explicit=ttl(exact)),triples=vanishing(m),panel=panel(m,low,exact))

if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True))
