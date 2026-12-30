"""Fresh FSDD holdout. No optimization or use of masked waveforms before judging.

Requires unchanged temporal_extra.py and temporal_extra_index.json beside this
script. Usage: python3 temporal_span.py /path/to/fsdd new_result.json
"""
from pathlib import Path
import hashlib
import json
import math
import sys

def digest(data):
    return hashlib.sha256(data).hexdigest()

HERE=Path(__file__).resolve().parent
BASE='27519e7cca911019591f9ede4103b15e9871faab289a3401db92d45c5ef359f8'
LOCK='19cc66d98b852d693e9210dae5661bec5fcf452ccb4fc9a66f8d28579c8d6c68'
assert digest((HERE/'temporal_extra.py').read_bytes())==BASE
import temporal_extra as old
import numpy as np
assert Path(old.__file__).resolve()==HERE/'temporal_extra.py'

N=old.N
L=old.LAGS
def index():
    buf=(HERE/'temporal_span_index.json').read_bytes()
    assert digest(buf)==LOCK
    idx=json.loads(buf)
    before=old.source_index()
    assert idx['commit']==before['commit'] and idx['previous_index']==old.LOCK
    for j in (0,1):
        prev={p[j] for p in before['items']}
        now={p[j] for p in idx['items']}
        assert len(now)==120 and not prev.intersection(now)
    return idx

def predict(history,burst):
    """Consumes only 70 ms of real prefix. Each next 10 ms decision is causal."""
    first,_,_=old.recover(history)
    rows=old.observations(history)
    h=rows[-1]
    r,b=old.memory(rows)
    support=(r+b)/2
    fresh=np.mean(old.memory(rows[-1:]),axis=0)
    m=int(np.argmax(h))
    q=int(np.argmax(h*(1+support)))
    assert int(np.argmax(h*(1+fresh)))==m
    assert np.min(support-fresh)>=-1e-12
    j=np.arange(burst*N)
    packet=j//N
    t=(1+j%N)/N
    def period(k):
        return history[j%L[k]-L[k]]
    def gain(s,k):
        # Nonnegative extension. Knots h, h*s, h*s**2, ... every 10 ms.
        return h[k]*(s[k]**packet)*(1.-t*(1.-s[k]))
    def draw(s,forced=None):
        k=int(np.argmax(h*(1+s))) if forced is None else forced
        return gain(s,k)*period(k)
    first95=np.argmax(h>=.95*h[m])
    v=period(m)
    gh= gain(support,m)
    gz= gain(fresh,m)
    R=gh*v
    Z=gz*v
    assert np.min(gh-gz)>=-1.e-12
    cycles=j//L[m]+1
    # Conditional mean assuming a single persistence factor per pitch cycle.
    conditional=(h[m]**cycles)*v
    D=R-Z
    bound=((2*conditional-R-Z)*D).reshape(-1,N).sum(axis=1)
    select=bound>0.
    decision=np.where(select[packet],R,Z)
    out={
        'renewal':draw(support),
        'silence':np.zeros(len(j)),
        'last_sample':np.full(len(j),history[-1]),
        'last_packet':history[j%N-N],
        'pitch_copy':v,
        'pitch_ncc':h[m]*v,
        'pitch_first95':h[first95]*period(first95),
        'latest_only':draw(h),
        'temporal_mean':draw(rows.mean(axis=0)),
        'two_ema':draw(np.mean(old.memory(rows,True),axis=0)),
        'ready_only':draw(r),
        'boundary_only':draw(b),
        'clock_reset':Z,
        'gain_only':R,
        'lag_only':h[q]*period(q),
        'reverse_past':draw(np.mean(old.memory(np.r_[rows[-2::-1],rows[-1:]]),axis=0)),
        'shift_history':draw(np.mean(old.memory(np.r_[np.roll(rows[:-1],len(h)//2,axis=1),
                                                      rows[-1:]]),axis=0))
    }
    for half in (1,2,4,8):
        z=np.zeros_like(h)
        alpha=-math.expm1(-math.log(2.)/half)
        for u in rows:
            z+=alpha*(u-z)
        out['ema_'+str(half)]=draw(z)
    assert list(first)==list(out)
    for name,pred in out.items():
        assert np.max(abs(pred[:N]-first[name]))<1.e-13, name
    out['cycle_mean']=conditional
    out['history_gate']=decision
    return out,select,bound,m!=q

def issue(root,idx,stride):
    assert stride in (8,11)
    burst=stride-7
    records=[]
    seal=hashlib.sha256()
    cases=0
    for key,(rel,oid) in enumerate(idx['items']):
        signal=old.read(root/rel,oid)
        for offset in range(0,len(signal)-stride*N+1,stride*N):
            x=signal[offset:offset+7*N].copy()
            pred,take,bound,changed=predict(x,burst)
            if burst==4 and offset==0:
                cut,c_take,c_bound,_=predict(x,2)
                assert all(np.array_equal(v[:2*N],cut[name]) for name,v in pred.items())
                assert np.array_equal(take[:2],c_take) and np.array_equal(bound[:2],c_bound)
                cases+=1
            matrix=np.stack(list(pred.values()))
            assert np.isfinite(matrix).all()
            seal.update(np.asarray([key,offset],dtype='<i8').tobytes())
            seal.update(matrix.astype('<f8').tobytes())
            seal.update(take.tobytes())
            seal.update(bound.astype('<f8').tobytes())
            records.append((key,offset,matrix,take,bound,changed))
    return records,list(pred),seal.hexdigest(),cases

def score(root,idx,payload,horizon):
    records,names,seal,cases=payload
    energy=np.zeros(120)
    count=np.zeros(120,dtype=int)
    sq=np.zeros((120,len(names)))
    # signed true and modelled reset-minus-history margins split by causal gate
    strata=np.zeros((120,2,2))
    gate_counts=np.zeros(2,dtype=int)
    physical=np.zeros((horizon,2))
    previous=-1
    changed=0
    error=0.
    reset,hist,gate=map(names.index,['clock_reset','gain_only','history_gate'])
    for key,offset,matrix,take,bound,switch in records:
        if key!=previous:
            rel,oid=idx['items'][key]
            signal=old.read(root/rel,oid)
            previous=key
        target=signal[offset+7*N:offset+(7+horizon)*N]
        X=matrix[:,:horizon*N]
        energy[key]+=np.dot(target,target)
        losses=((X-target)**2).reshape(len(names),horizon,N).sum(axis=2)
        sq[key]+=losses.sum(axis=1)
        count[key]+=1
        changed+=int(switch)
        actual=losses[reset]-losses[hist]
        dot=((2*target-X[reset]-X[hist])*(X[hist]-X[reset])).reshape(horizon,N).sum(axis=1)
        error=max(error,float(np.max(abs(actual-dot))))
        for k in range(horizon):
            j=int(take[k])
            gate_counts[j]+=1
            strata[key,j,0]+=actual[k]
            strata[key,j,1]+=bound[k]
            physical[k,0]+=actual[k]
            physical[k,1]+=bound[k]
    assert error<1.e-11
    speakers=sorted({p.split('_')[1] for p,_ in idx['items']})
    groups={}; splits=[]
    for sp in speakers:
        ids=[i for i,(p,_) in enumerate(idx['items']) if p.split('_')[1]==sp]
        denominator=energy[ids].sum()
        assert denominator>0 and len(ids)==20
        groups[sp]=(sq[ids].sum(axis=0)/denominator)
        splits.append(strata[ids].sum(axis=0)/denominator)
    mean=np.stack(list(groups.values())).mean(axis=0)
    parts=np.mean(splits,axis=0)
    assert abs(mean[reset]-mean[gate]-parts[1,0])<1.e-12
    assert abs(mean[gate]-mean[hist]-parts[0,0])<1.e-12
    stats={}
    for i,k in enumerate(names):
        stats[k]=dict(speaker_macro_nmse=float(mean[i]),
                      global_snr_db=float(10*math.log10(energy.sum()/sq[:,i].sum())),
                      gate_wins_clips=int(np.count_nonzero(sq[:,gate]<sq[:,i])),
                      gate_loses_clips=int(np.count_nonzero(sq[:,gate]>sq[:,i])),
                      gate_wins_speakers=sum(int(v[gate]<v[i]) for v in groups.values()))
    report={}
    for i,k in enumerate(('skip','take')):
        report[k]=dict(subpackets=int(gate_counts[i]),
                       actual_contribution=float(parts[i,0]),model_contribution=float(parts[i,1]))
    return dict(windows=len(records),scored_files=int(np.count_nonzero(count)),lag_changes=changed,
                horizon_ms=horizon*10,forecast_sha256=seal,prefix_checks=cases,
                max_margin_identity_error=error,gate_decomposition=report,
                metrics=stats,per_speaker={g:dict(zip(names,v.tolist())) for g,v in groups.items()})

def run(root,dest):
    ix=index()
    root=Path(root)
    # Both protocols are committed in memory before joining any labels.
    single=issue(root,ix,8)
    matched=issue(root,ix,11)
    results=dict(original_10=score(root,ix,single,1))
    for h in (1,2,4):
        results['matched_'+str(h*10)]=score(root,ix,matched,h)
    p=results['matched_40']['metrics']
    criteria={k:p['history_gate']['speaker_macro_nmse']<p[k]['speaker_macro_nmse']
              for k in ('clock_reset','gain_only','cycle_mean')}
    artifact=dict(source_sha256=digest(Path(__file__).read_bytes()),parent_sha256=BASE,
            index_sha256=LOCK,numpy=np.__version__,primary='matched_40.speaker_macro_nmse',
            main='history_gate',primary_beats=criteria,all_pass=all(criteria.values()),results=results)
    with Path(dest).open('x') as f:
        json.dump(artifact,f,indent=2,allow_nan=False)
        f.write('\n')
    for label,row in results.items():
        print(label,row['windows'],row['scored_files'],row['lag_changes'],row['gate_decomposition'])
        print({k:round(v['speaker_macro_nmse'],6) for k,v in row['metrics'].items()})
    print(criteria)

if __name__=='__main__':
    run(*sys.argv[1:])
