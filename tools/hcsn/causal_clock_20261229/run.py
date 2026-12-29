"""Empirical clock checks. Prior panel outcomes are retrospective only."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
from scipy.linalg import expm
from factorized import Bank, Stream, JointBank
from clock import Native, FIELD, MODES, HOUR, ROOT, RISK, Q, check, flow, quantize, step
from infer import verified_model

FREEZE='9070653c75083d3018182731e80c761d7bc50ebcb33ce8fdf1e7784069c8a4fd'
METHODS=('event','wall','mixture')


def verify():
    data=(ROOT/'FREEZE.sha256').read_bytes()
    check(sha256(data).hexdigest()==FREEZE,'freeze')
    for line in data.decode().splitlines():
        h,path=line.split('  ',1)
        check(sha256((ROOT/path).read_bytes()).hexdigest()==h,'input '+path)


def nll(p,y):
    return -np.log(np.where(y,p,1-p))


def synthetic(diagonal,seed,index,op):
    # Generate a latent path by redrawing the state at random transition times.
    n,t=256,64
    rng=np.random.default_rng(seed)
    gaps=np.full((n,t),HOUR,np.int64) if diagonal else rng.choice([6000,12*HOUR],(n,t))
    gaps[:,0]=0
    lo,hi,pi=MODES[1,1:]
    hidden=rng.random(n)<pi
    y=np.zeros((n,t),np.int32)
    pred=np.zeros((n,t,3))
    w=np.zeros((n,t,2))
    bank=Bank(n,op,prior=[0,1,0,0])
    for k,dt in enumerate(gaps.T):
        if k:
            retention=.75 if index==0 else np.power(.75,dt/HOUR)
            hidden=np.where(rng.random(n)<retention, hidden, rng.random(n)<pi)
        y[:,k]=(rng.random(n)<np.where(hidden,hi,lo))
        pred[:,k]=bank.assimilate(int(k>0),dt,y[:,k])
        w[:,k]=bank.posterior()
    losses=nll(pred,y[...,None])
    cum=np.cumsum(losses,axis=1)
    regret=cum[:,:,2]-np.min(cum[:,:,:2],axis=2)
    check(regret.max()<=np.log(2)+1e-10,'mixture bound')
    if diagonal:
        check(np.array_equal(pred[:,:,0],pred[:,:,1]),'non-identifiable check')
    z=w[:,-1,index]
    return dict(seed=seed, n=n,t=t, posterior_true=float(z.mean()),
                strict_true=int((z>.5).sum()), ties=int((z==.5).sum()),
                max_cumulative_regret=float(regret.max()),
                by_clock={name:dict(brier=float(((pred[:,:,j]-y)**2).mean()),
                    nll=float(losses[:,:,j].mean())) for j,name in enumerate(METHODS)})


def arithmetic(op):
    gaps=np.array([0,1e-9,1e-6,.005,.1,1.,10.,1000.])
    expected=np.empty((len(gaps),4,5))
    for j,x in enumerate(gaps):
        for i,(eq,rate,hit,drive,steady,unit) in enumerate(FIELD.T):
            gen=np.array([[-.75,.1875*hit,.75*9/16],[0,-rate,.5],[0,0,0]])
            m=expm(x*unit*gen)
            expected[j,i]=[m[0,0],m[0,1],m[0,2],m[1,1],m[1,2]]
    exact=np.stack(flow(gaps),axis=-1)
    exp_err=float(abs(exact-expected).max())
    check(exp_err<1e-12,'matrix exponential')
    rng=np.random.default_rng(12012)
    n=128
    b,a=rng.integers(0,Q+1,(2,n,4),dtype=np.int64)
    def exact_update(dt,b,a):
        db,g,rb,da,ra=flow(dt)
        return db*b+g*a+rb,da*a+ra
    total=np.geomspace(1e-7,30,n)
    real=np.stack(exact_update(total,b/Q,a/Q))
    direct=np.stack(op(quantize(flow(total)),b,a))
    split={}
    for m in (1,2,16,256,4096):
        qp=quantize(flow(total/m))
        z,x=b,a
        f,h=b/Q,a/Q
        for _ in range(m):
            z,x=op(qp,z,x)
            f,h=exact_update(total/m,f,h)
        values=np.stack((z,x))
        delta=abs(values/Q-real)
        check(float(delta.max())<=(3.5*m/Q+1e-13),'quantized splitting bound')
        split[m]=dict(q24_full_delta_words=int(abs(values-direct).max()),
                      max_real_error=float(delta.max()), ready_real_error=float(delta[1].max()),
                      fp64_semigroup_error=float(abs(np.stack((f,h))-real).max()))
    q0=quantize(flow(np.zeros(n)))
    check(np.array_equal(np.stack(op(q0,b,a)),np.stack((b,a))),'zero must be identity')
    # Deliberately expose the nearest-word dead zone below one Q24 quantum.
    dt=np.array([1./HOUR,1000./HOUR])
    qa=quantize(flow(dt))[3]
    return dict(expm_max_error=exp_err, zero_exact=True,split=split,
                decay_word_deficit_1ms_1s=(Q-qa[:,0]).tolist())


def contract(op):
    events=[('a',0,1),('b',15_000,0),('c',15_000,1),('d',45_000,None),('e',HOUR,1)]
    plain,probed,repeated=[Stream(op) for _ in range(3)]
    for key,t,y in events:
        plain.observe(key,t,y)
        if probed.now is not None:
            for x in np.linspace(probed.now,t,50).astype(int):
                probed.predict(int(x))
        probed.observe(key,t,y)
        repeated.observe(key,t,y)
        check(not repeated.observe(key,t,y),'double count')
    check(not repeated.observe(*events[0]),'old replay')
    same=lambda u,v: all(np.array_equal(getattr(u.bank,k),getattr(v.bank,k))
                         for k in ('b','a','logmass','clock_log'))
    check(same(plain,probed) and same(plain,repeated),'mutating reads or duplicate')
    rejected=0
    for bad in [('a',0,0),('late',14_000,1),('bogus',HOUR+10,5)]:
        try:
            repeated.observe(*bad)
        except ValueError:
            rejected+=1
    check(rejected==3 and same(plain,repeated),'invalid event acceptance')
    left,right=Stream(op),Stream(op)
    for key,t,y in events[:3]:
        left.observe(key,t,y)
        right.observe(key,t,y)
    left.observe(*events[3])
    l,r=left.predict(HOUR,1),right.predict(HOUR,1)
    check(l[1]==r[1] and l[0]!=r[0],'missing event contract')
    return dict(duplicates_ignored=6, read_only_queries=200,
                replay_identical=True,rejections=rejected,with_missing=l.tolist(),without_missing=r.tolist())


def same_events(op):
    y=np.array([0,0,1,1,0,1,0,0,0,1,1,1],np.int32)
    gaps=np.array([6000,HOUR,12*HOUR])
    x=np.zeros((4,len(y),32),'f')
    x[:3,:,0]=1-2*y
    # Last row repeats the preceding input at position 4 and drops the final one.
    x[3,:,0]=1-2*np.insert(y,4,y[3])[:len(y)]
    m=verified_model('0.1B')
    keys,states=m.run(x)
    dense=1-m.predict(keys)[:,:,2,0].astype(float)
    check(np.array_equal(dense[0],dense[1]) and np.array_equal(dense[1],dense[2]),'dense timing')
    bank=Bank(3,op)
    initial=JointBank(3,op)
    records=[]
    old=[]
    for j,yy in enumerate(y):
        records.append(bank.assimilate(int(j>0),gaps if j else gaps*0,int(yy)))
        old.append(initial.assimilate(int(j>0),gaps if j else gaps*0,int(yy)))
    records=np.stack(records,1)
    check(np.array_equal(records[0,:,0],records[2,:,0]),'event clock')
    return dict(events=y.tolist(),gap_ms=gaps.tolist(),
                joint_v1_rounding_spread=float(np.ptp(np.stack(old,1)[:,:,0],0).max()),dense_max_gap_delta=float(np.ptp(dense[:3],0).max()),
                event_max_gap_delta=float(np.ptp(records[:,:,0],0).max()),
                wall_max_gap_delta=float(np.ptp(records[:,:,1],0).max()),
                dense_extra_tick_suffix_delta=float(abs(dense[3,5:]-dense[0,4:-1]).max()),
                wall_risk=records[:,:,1].tolist(),dense=dense[0].tolist())


def load_history():
    rows=json.loads((RISK/'public_panel.json').read_bytes())
    seen=json.loads((RISK/'results/evaluation.json').read_bytes())
    removed={(r['repo'],r['workflow']) for r in seen['overlap']['dropped']}
    streams=[r for r in rows if (r['repo'],r['workflow']) not in removed]
    ids=[v for row in streams for v in row['run_ids'][8:]]
    truth=[1-v for row in streams for v in row['y'][8:]]
    with np.load(RISK/'results/forecasts.npz',allow_pickle=False) as a:
        check(np.array_equal(ids,a['run_id']) and np.array_equal(truth,a['failure']),'history mismatch')
        older={k:a[k] for k in ('burst','dense','jeffreys_transition')}
    return streams,np.array(ids),np.array(truth),older


def history(op):
    streams,ids,truth,old=load_history()
    forecasts={k:[] for k in ('event','last_gap','last_mix','actual_gap','actual_mix')}
    full_errors=[]
    elapsed=[]
    priors=[]
    for r in streams:
        t=[datetime.fromisoformat(x) for x in r['t']]
        gaps=[0]+[int((v-u).total_seconds()*1000) for u,v in zip(t,t[1:])]
        elapsed.extend(gaps[8:])
        integer=Bank(1,op)
        real=Bank(1,None)
        for i,success in enumerate(r['y']):
            if i>=8:
                # Produced using only the previous gap and the prefix.
                predicted=integer.view(1,gaps[i-1])[0][0]
                forecasts['last_gap'].append(predicted[1])
                forecasts['last_mix'].append(predicted[2])
                priors.append(float(integer.posterior()[0,1]))
            given=integer.assimilate(int(i>0),gaps[i],1-success)[0]
            fp=real.assimilate(int(i>0),gaps[i],1-success)[0]
            if i>=8:
                forecasts['event'].append(given[0])
                forecasts['actual_gap'].append(given[1])
                forecasts['actual_mix'].append(given[2])
                full_errors.append(abs(given-fp))
    pred={k:np.array(v) for k,v in forecasts.items()}
    delta=float(abs(pred['event']-old['burst']).max())
    check(delta<1e-12,'event version changed')
    pred.update(dense=old['dense'],jeffreys=old['jeffreys_transition'])
    repos=sorted({r['repo'] for r in streams})
    def macro(x):
        values={k:[] for k in repos}
        pos=0
        for stream in streams:
            m=len(stream['y'])-8
            values[stream['repo']].append(float(x[pos:pos+m].mean()))
            pos+=m
        check(pos==len(x),'misaligned')
        return np.array([np.mean(values[k]) for k in repos])
    ref=macro((pred['event']-truth)**2)
    scores={}
    for name,y in pred.items():
        p=np.clip(y,0.,1.)
        b=macro((p-truth)**2)
        decisions=6*p>=1
        fp=decisions&(truth==0)
        fn=(~decisions)&(truth==1)
        log=macro(nll(np.clip(y,1e-12,1-1e-12),truth))
        scores[name]=dict(brier=float(b.mean()),nll=float(log.mean()),cost5=float(macro(fp+5*fn).mean()),
            fp=int(fp.sum()),fn=int(fn.sum()),brier_by_repo=dict(zip(repos,b.tolist())),
            wins=int((b-ref < -1e-10).sum()),losses=int((b-ref>1e-10).sum()),
            clipped_for_log=int(np.count_nonzero((y<1e-12)|(y>1-1e-12))))
    result=dict(n=len(ids),failures=int(truth.sum()),stored_event_error=delta,
                gap_sec_quantiles_0_25_50_75_100=(np.quantile(elapsed,[0,.25,.5,.75,1])/1000).tolist(),
                conditional_fp64_max_abs=np.max(full_errors,0).tolist(),scores=scores)
    return result,dict(run_id=ids,failure=truth,actual_ms=np.asarray(elapsed),wall_weight=np.asarray(priors),**pred)


def execute(dest):
    verify()
    dest.mkdir(parents=True,exist_ok=False)
    res=dict(freeze=FREEZE,threads=os.environ.get('OPENBLAS_NUM_THREADS'),
             numpy=np.__version__,field=FIELD.tolist())
    with TemporaryDirectory() as t:
        op=Native(t)
        res['arithmetic']=arithmetic(op)
        res['contract']=contract(op)
        res['same_events']=same_events(op)
        res['synthetic']={k:synthetic(k=='diagonal',291023+i,i if i<2 else 0,op)
                          for i,k in enumerate(['event','wall','diagonal'])}
        res['history'],trace=history(op)
        res['native']=op.report
    np.savez_compressed(dest/'history.npz',**trace)
    res['hashes']={p.name:sha256(p.read_bytes()).hexdigest()
                   for p in (ROOT/'run.py',ROOT/'factorized.py',dest/'history.npz')}
    (dest/'results.json').write_text(json.dumps(res,indent=2,allow_nan=False)+'\n')
    print(json.dumps(res['synthetic']))
    print({k:round(v['brier'],7) for k,v in res['history']['scores'].items()})


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('dest',type=Path)
    execute(ap.parse_args().dest)
