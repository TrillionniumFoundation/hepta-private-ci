"""Causal observer, delayed centered transitions and direct PRED row materialization."""
import os
for env in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[env]='1'

import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import numpy as np

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_learn_delay_20261229'
sys.path.insert(0,str(HERE.parent/'learn_real_20261229'))
from run import PINS,PARENT,Q,sha,check,qrows
PLAN='51c3c4dd895efdc2f5f813b63d80c08059cacda285efa386706d4383f6903586'
R=65/64
ARMS=('paired','unpaired','reverse','shift','wrong','frozen')
SIMPLE=('counter','ideal','analytic')
EXPERTS=('parent','last','laplace','six','compact','ema')
EPS=1.e-10


class Source:
    """Order of release is local, not authenticated by a live event provider."""
    def __init__(self,repo):
        check(sha((OUT/'PLAN.md').read_bytes())==PLAN,'protocol')
        rows=[]
        for key,digest in PINS.items():
            raw=(repo/'research'/('hcsn_'+key)/'panel.json').read_bytes()
            check(sha(raw)==digest,'panel')
            rows.extend(json.loads(raw))
        check(len(rows)==92 and len(set((s['repo'],s['workflow']) for s in rows))==92,'streams')
        self.repos=[s['repo'] for s in rows]
        check(len(set(self.repos))==28,'owners')
        self._rows=rows
        self._last=[None]*len(rows)
        self._seen=set()
        self.next=0
        self._sealed=31
        self.audit=sha256()

    def release(self,t):
        check(t==self.next and 0<=t<=self._sealed and t<48,'not yet sealed')
        bits=[]
        for i,s in enumerate(self._rows):
            stamp=datetime.fromisoformat(s['t'][t])
            check((t==0 or self._last[i]<stamp) and s['run_ids'][t] not in self._seen,'order')
            self._last[i]=stamp
            self._seen.add(s['run_ids'][t])
            b=s['y'][t]
            check(type(b) is int and b in (0,1),'bit')
            bits.append(b)
        self.audit.update(bytes([t])+bytes(bits))
        self.next+=1
        return np.array(bits,dtype='<i8')

    def seal(self,t,forecasts):
        check(t==self.next and self._sealed==t-1 and 32<=t<48,'stale seal')
        check(set(forecasts)==set(ARMS+SIMPLE+EXPERTS),'incomplete forecast')
        for k in ARMS+SIMPLE+EXPERTS:
            v=np.asarray(forecasts[k],dtype='<f8')
            check(v.shape==(92,) and np.isfinite(v).all(),'forecast shape')
            self.audit.update(k.encode()+v.tobytes())
        self._sealed=t


def cache_model(path):
    from tools.hcsn.stem_host_20261228.model import Stem
    class Cache(Stem):
        def __init__(self):
            super().__init__(path)
            self.cache={}
        def tensor(self,name):
            if name not in self.cache:
                value=super().tensor(name)
                value.flags.writeable=False
                self.cache[name]=value
                return value
            value=self.cache[name]
            self.used.add(name)
            if name in self.edited:
                self.modified.add(name)
            if self.stream_hash is not None:
                self.stream_hash.update(value.data)
            return value
    return Cache()


def causal_input(y,j):
    from tools.hcsn.rust_consume_20261228.exercise import panel_input,quant
    # Neither the future nor any second observation channel is consulted.
    table=np.stack([panel_input([[v]*16]*8)[0][0,j%16] for v in (0,1)])
    return (quant(table[y]).astype(float)/Q).astype('<f4')[:,None,:]


def q24(value):
    check(np.isfinite(value).all() and np.abs(value).max()<=8.,'Q24')
    return np.rint(value.astype(float)*Q).astype('<i8')


def status(obs,perc):
    return (np.sign(perc)==(2*obs-1))&(abs(perc)<=int(R*Q))


def table(actions,labels):
    check(actions.shape==labels.shape and np.isin(labels,[0,1]).all(),'closed pairs')
    counts=np.array([(actions==v).sum() for v in (0,1)],dtype='<i8')
    success=np.array([labels[actions==v].sum() for v in (0,1)],dtype='<i8')
    return np.stack((counts,success))


def probabilities(facts,mode):
    totals,succ=facts
    n,m=int(totals.sum()),int(succ.sum())
    check(0<=m<=n and np.all((0<=succ)&(succ<=totals)),'counts')
    q=(m+.5)/(n+1)
    D=n*succ-totals*m
    check(D.sum()==0,'contrast')
    sign=-1 if mode=='wrong' else (0 if mode=='unpaired' else 1)
    values=np.array([q if count<2 or d==0 else q+sign*int(d)/((n+1)*(int(count)+2))
                    for count,d in zip(totals,D)])
    if mode!='wrong':
        check(np.all((0<=values)&(values<=1)),'posterior bound')
    return values.clip(0.,1.),dict(insufficient=totals<2,zero=D==0,wrong_clips=int(np.sum((values<0)|(values>1))))


def plan(x,bits,frozen):
    # bits include the current observed bit. Only earlier states are eligible.
    old=x[:-1]
    valid=old>=0
    keys=old[valid]
    labels=bits[1:][valid]
    paired=table(keys,labels)
    if frozen is None:
        frozen=paired.copy()
    arms=[]
    flags={}
    for name in ARMS:
        if name=='reverse':
            counts=table(keys,labels[::-1])
        elif name=='shift':
            counts=table(keys,np.roll(labels,-3))
        else:
            counts=frozen if name=='frozen' else paired
        result,flag=probabilities(counts,name)
        flags[name]=flag
        arms.append(result)
    return np.array(arms),flags,frozen


def edit_rows(perc,pair):
    center=(pair[:,:,1]+pair[:,:,0])*.5
    slope=(pair[:,:,1]-pair[:,:,0])/(2*R)
    revised=slope[:,:,None]*perc.astype(float)
    revised[:,:,-1]+=center
    return revised.astype('<f4'),center,slope


def reread(rows,path):
    expected=rows.tobytes()
    with path.open('wb') as stream:
        stream.write(expected)
        stream.flush()
        os.fsync(stream.fileno())
    data=path.read_bytes()
    check(data==expected,'artifact')
    return np.frombuffer(data,dtype='<f4').reshape(rows.shape)


def stats(repos,truth,pred):
    check(truth.shape==(92,16) and np.isin(truth,[0,1]).all(),'truth')
    names=sorted(set(repos))
    def grouped(v):
        return np.array([v[np.equal(repos,key)].mean() for key in names])
    results={}
    group={}
    for k,p in pred.items():
        check(p.shape==truth.shape and np.isfinite(p).all(),'score')
        q=p.clip(0.,1.)
        loss=(q-truth)**2
        group[k]=grouped(loss.mean(1))
        risk=grouped(.5*np.log(np.exp(2*loss).mean(1)))
        results[k]=dict(brier=float(group[k].mean()),risk=float(risk.mean()),
            below=int((p<0).sum()),above=int((p>1).sum()),
            zero=int((p==0).sum()),one=int((p==1).sum()),endpoints=int(((p<=0)|(p>=1)).sum()),
            failure_as_success=int(((q>=.5)&(truth==0)).sum()),success_as_failure=int(((q<.5)&(truth==1)).sum()))
    boot=np.random.Generator(np.random.PCG64(333248)).integers(0,len(names),size=(20000,len(names)))
    comparisons={}
    for k in group:
        if k=='paired':
            continue
        advantage=group[k]-group['paired']
        interval=np.quantile(advantage[boot].mean(axis=1),[.025,.975])
        drop=float((advantage.sum()-advantage.max())/(len(advantage)-1))
        wins=int((advantage>EPS).sum())
        diff=abs(pred[k]-pred['paired'])
        comparisons[k]=dict(mean_gain=float(advantage.mean()),bootstrap95=interval.tolist(),
                    wins=wins,losses=int((advantage< -EPS).sum()),ties=int((abs(advantage)<=EPS).sum()),
                    min_drop_one=drop,passes=bool(advantage.mean()>EPS and drop>EPS and wins>=15),
                    max_abs_forecast_gap=float(diff.max()),mean_abs_forecast_gap=float(diff.mean()))
    return dict(scores=results,comparisons=comparisons,failures=int((truth==0).sum()),
                primary_pass=all(comparisons[k]['passes'] for k in ARMS[1:5]),
                use_of_later_feedback_pass=comparisons['frozen']['passes'],
                extra_value_pass=all(v['passes'] for v in comparisons.values()))


def evaluate(repo,weights,verify=None):
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.standalone_20261228.hcsn import HEADS
    from tools.hcsn.brier_guard_20261228.reduced import generate
    channel=Source(repo)
    m=cache_model(weights)
    check(m.expected==PARENT and len(m.tensors)==208,'base')
    heads=np.concatenate([np.column_stack([m.tensor('heads.'+name+suffix)
                            for suffix in ('.weight','.bias')]) for name in HEADS])
    check(heads.shape==(28,1025) and HEADS[0]=='PERC' and HEADS[2]=='PRED','head order')
    identity=sha(heads.tobytes())
    parent=heads[8].copy()
    previous=np.broadcast_to(parent,(92,6,1025))
    outcomes=[]
    acts=[]
    paths={k:[] for k in ARMS+SIMPLE+EXPERTS}
    stats_by_tick=[]
    invalid=[]
    frozen=[None]*92
    patch_hash=sha256()
    score_hash=sha256()
    trunk_hash=sha256()
    inputs_hash=sha256()
    state=None
    baseline_memory={}
    peak=0.
    maximum_perc=0
    bytes_written=0
    # Counter-only comparator updates four transition frequencies online.
    counter=np.zeros((92,2,2),dtype='<i8')
    if verify:
        verify.begin(heads)
    with TemporaryDirectory() as directory:
        checkpoint=Path(directory)/'pred.f32'
        for j in range(47):
            b=channel.release(j)
            if j>0:
                counter[np.arange(92),outcomes[-1],b]+=1
            outcomes.append(b)
            x=causal_input(b,j)
            inputs_hash.update(x.tobytes())
            hidden,raw,state=m.forward(x,state)
            check(m.last_digest==PARENT and len(m.used)==208 and state.shape[:3]==(24,2,92),'trunk')
            h=q24(hidden[:,0])
            scores=qrows(h,heads)
            joined=np.concatenate([raw[k][:,0] for k in HEADS],axis=1)
            peak=max(peak,float(np.abs(joined.astype(float)-scores/Q).max()))
            trunk_hash.update(h.tobytes())
            score_hash.update(scores.tobytes())
            perc=scores[:,0]
            maximum_perc=max(maximum_perc,int(abs(perc).max()))
            valid=status(b,perc)
            invalid.append(int((~valid).sum()))
            acts.append(np.where(valid,(perc>0).astype('<i8'),-1))
            if verify:
                verify.step(j,b,hidden[:,0],scores)
            if j<31:
                continue
            seen=np.stack(outcomes,axis=1)
            observed=np.stack(acts,axis=1)
            pair=[]
            flags=[]
            cheap=[]
            refs=[]
            for i in range(92):
                terms,flag,initial=plan(observed[i],seen[i],frozen[i])
                frozen[i]=initial
                pair.append(terms)
                flags.append(flag)
                independent=np.stack([counter[i].sum(axis=1),counter[i,:,1]])
                hard,_=probabilities(independent,'paired')
                if np.all(observed[i]>=0):
                    check(np.array_equal(hard,terms[0]),'transition counter identity')
                cheap.append(hard)
                refs.append(generate(seen[i],True)[0][-1])
            pair=np.asarray(pair)
            cheap=np.asarray(cheap)
            rows,center,slope=edit_rows(heads[0],pair)
            rows[~valid]=parent
            rows=reread(rows,checkpoint)
            patch_hash.update(rows.tobytes())
            bytes_written+=rows.nbytes
            changed=(previous.view('<u4')!=rows.view('<u4')).sum(axis=2)
            previous=rows
            observed_rows=np.stack([qrows(v,u) for v,u in zip(h,rows)])
            fp=np.einsum('id,iad->ia',hidden[:,0],rows[:,:,:-1])+rows[:,:,-1]
            peak=max(peak,float(abs(fp.astype(float)-observed_rows/Q).max()))
            check(peak<=1e-4,'quantization error')
            fixed={k:observed_rows[:,i]/Q for i,k in enumerate(ARMS)}
            compact,six,ema=np.asarray(refs).T
            fixed.update(counter=cheap[np.arange(92),b],
                   ideal=cheap.mean(1)+(cheap[:,1]-cheap[:,0])*(2*b-1)/(2*R),
                   analytic=np.where(valid,center[:,0]+slope[:,0]*(perc/Q),scores[:,8]/Q),
                   parent=scores[:,8]/Q,last=b,laplace=(1+seen.sum(axis=1))/(seen.shape[1]+2),
                   compact=compact,six=six,ema=ema)
            if verify:
                verify.issue(j,rows,observed_rows,fixed)
            report=dict(target=j+1,first_visible=0,last_visible=j,invalid_current=invalid[-1],
                        closed_pairs=int((observed[:,:-1]>=0).sum()),groups={})
            for k,name in enumerate(ARMS):
                small=np.array([f[name]['insufficient'] for f in flags])
                zero=np.array([f[name]['zero'] for f in flags])
                fallback=small|zero
                report['groups'][name]=dict(insufficient=int(small.sum()),zero_contrast=int(zero.sum()),
                    both_reasons=int((small&zero).sum()),fall_back_states=int(fallback.sum()),
                    fall_back_both=int(fallback.all(1).sum()),
                    fall_back_current=int((valid&fallback[np.arange(92),b]).sum()),
                    wrong_sign_clips=sum(f[name]['wrong_clips'] for f in flags),
                    changed_rows=int((changed[:,k]>0).sum()),unchanged_rows=int((changed[:,k]==0).sum()),
                    changed_scalars=int(changed[:,k].sum()))
            stats_by_tick.append(report)
            channel.seal(j+1,fixed)
            for k,v in fixed.items():
                paths[k].append(v.copy())
        outcomes.append(channel.release(47))
        if verify:
            verify.finish()
    check(channel.next==48 and len(channel._seen)==92*48,'release')
    check(sha(heads.tobytes())==identity and np.array_equal(parent,m.tensor('heads.PRED.weight')[0].tolist()+
          [float(m.tensor('heads.PRED.bias')[0])]),'original untouched')
    totals={k:{s:sum(t['groups'][k][s] for t in stats_by_tick)
            for s in stats_by_tick[0]['groups'][k]} for k in ARMS}
    predictions={k:np.stack(steps,axis=1) for k,steps in paths.items()}
    labels=np.stack(outcomes[32:],axis=1)
    for k in ARMS:
        check(totals[k]['unchanged_rows']+totals[k]['changed_rows']==1472,'rows')
    return dict(plan=PLAN,panels=PINS,production=False,online=False,authority=False,
              streams=92,repos=28,targets=1472,releases=48,initial_observations=32,
              evaluation=stats(channel.repos,labels,predictions),fallback_totals=totals,
              fallback_by_target=stats_by_tick,physical=dict(parent=m.receipt(),whole_steps=47,
              event_positions=47*92,prediction_slots=47*92*28,wrong_or_invalid=sum(invalid),
              invalid_by_position=invalid,maximum_abs_perc_q24=maximum_perc,peak_f32_integer=peak,
              heads_f32=identity,patches=patch_hash.hexdigest(),scores=score_hash.hexdigest(),
              hidden=trunk_hash.hexdigest(),input=inputs_hash.hexdigest(),release_trace=channel.audit.hexdigest(),
              retained_parent=True,patch_bytes_all_arms=bytes_written,patch_bytes_each_step_per_arm_per_stream=4100,
              raw_frequency_counter_bits=4*6+1,raw_frequency_counter_implementation_bytes_per_stream=4*8+8))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo',type=Path)
    parser.add_argument('weights',type=Path)
    args=parser.parse_args()
    print(json.dumps(evaluate(args.repo,args.weights),indent=2,sort_keys=True))
