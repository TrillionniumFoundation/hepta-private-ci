"""Replay only events 17 to 32 in three old, published historical panels."""
import os
for _key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_key]='1'
from pathlib import Path
import argparse
from collections import Counter
from datetime import datetime
import json
import sys
from tempfile import TemporaryDirectory
from bounded import INDEX,ARMS,Q,q24,check,sha,trace,build,bound
from run import PINS,PARENT,physical,qrows,summarize,encode_cases
import numpy as np

OUT=Path(__file__).resolve().parents[3]/'research/hcsn_learn_guard_20261229'
PLAN='80db4a63c007f3c433a890a5296f600bc939b11003b0fb8e67da3a53e29047e4'


def read(root):
    check(sha((OUT/'PLAN.md').read_bytes())==PLAN,'frozen study')
    initial=set()
    selected=set()
    repos=[]
    times=[]
    outcomes=[]
    for key,expected in PINS.items():
        data=(root/'research'/('hcsn_'+key)/'panel.json').read_bytes()
        check(sha(data)==expected,'source')
        for stream in json.loads(data):
            check(len(stream['run_ids'])==len(stream['t'])==len(stream['y'])>=32,'source length')
            original=stream['run_ids'][:16]
            ids=stream['run_ids'][16:32]
            check(len(set(ids))==16 and selected.isdisjoint(ids),'run overlap')
            selected.update(ids)
            initial.update(original)
            repos.append(stream['repo'])
            t=list(map(datetime.fromisoformat,stream['t'][16:32]))
            check(all(a<b for a,b in zip(t,t[1:])),'timestamps')
            times.append([10+int((v-t[0]).total_seconds()*1e6) for v in t])
            outcomes.append(stream['y'][16:32])
    check(len(selected)==len(initial)==92*16 and initial.isdisjoint(selected),'panel overlap')
    check(len(repos)==92 and len(set(repos))==28 and np.isin(outcomes,[0,1]).all(),'panel')
    return repos,times,np.array(outcomes,dtype='<i8')


def controls(y,original):
    from tools.hcsn.brier_guard_20261228.reduced import generate
    closed=[]
    for stream in y:
        preds=[generate(stream[:j],True)[0][-1] for j in range(9,16)]
        check(np.array_equal(preds,generate(stream[:15],True)[0][1:]),'causal fixed controls')
        closed.append(preds)
    compact,six,ema=np.array(closed).transpose(2,0,1)
    prior=(y[:,:8].sum(axis=1,keepdims=True)+1)/10
    return dict(last=y[:,8:15],fixed=np.repeat(prior,7,axis=1),half=(prior+original)/2,
                running=(y.cumsum(axis=1)[:,8:15]+1)/np.arange(11,18),
                compact=compact,six=six,ema=ema)


def properties(values):
    return dict(negative=int((values<0).sum()),above_one=int((values>1).sum()),
                exact_zero=int((values==0).sum()),exact_one=int((values==1).sum()),
                endpoints_after_clip=int(((values<=0)|(values>=1)).sum()))


def persist(pack):
    with TemporaryDirectory() as folder:
        path=Path(folder)/'rows.f32'
        with path.open('xb') as dest:
            dest.write(pack.tobytes())
            dest.flush()
            os.fsync(dest.fileno())
        raw=path.read_bytes()
    check(raw==pack.tobytes(),'physical candidates')
    return np.frombuffer(raw,dtype='<f4').reshape(pack.shape)


def inspect(base,rows,cert,h0,h1,original,new_before,new_after):
    reports={}
    other=np.delete(np.arange(1025),np.sort(INDEX))
    pre=np.asarray(original[0])[:,:,8]
    post=np.asarray(original[1])[:,:,8]
    for idx,name in enumerate(ARMS):
        group=rows[:,idx]
        count=(group.view('<u4')!=base.view('<u4')).sum(1)
        facts=dict(changed_scalars=int(count.sum()),changed_bytes=4*int(count.sum()),
            updates=int((count!=0).sum()),unchanged=int((count==0).sum()),
            min_scalars=int(count.min()),max_scalars=int(count.max()))
        reports[name]=facts
        if name=='legacy':
            continue
        check(np.all(group[:,other]==base[other]),'unselected scalar')
        exponent=[]
        full=[]
        max_local=0
        gap=[]
        peak=0
        for n,row in enumerate(group):
            k,g,l=cert[n][idx]
            exponent.append(str(k) if k is not None else 'no-op')
            full.append(g)
            dp=abs(new_before[n,:,idx]-pre[n])
            dq=abs(new_after[n,:,idx]-post[n])
            v=q24(row[INDEX])-q24(base[INDEX])
            u,b=bound(h0[n],v)
            _,later=bound(h1[n],v)
            check(u==g and np.array_equal(l,b),'readback witness')
            check(np.all(dp<=b) and np.all(dq<=later) and max(dp.max(),dq.max())<=g,'actual error')
            if name!='unbounded':
                p=pre[n].clip(0,Q)
                check(g<=Q//8 and np.all(2*b<=np.minimum(p,Q-p)),'absolute trust')
            max_local=max(max_local,int(max(b)))
            gap.append(int(g-max(dq)))
            peak=max(peak,int(max(dq)))
        facts.update(exponent_histogram=dict(Counter(exponent)),maximum_universal_q24=max(full),
                     maximum_prefix_local_q24=max_local,max_observed_shift_q24=peak,
                     min_universal_minus_observed_q24=min(gap))
    return reports


def run(repo,weights):
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.stem_host_20261228.model import Stem
    from tools.hcsn.standalone_20261228.hcsn import HEADS
    repos,times,y=read(repo)
    m=Stem(weights)
    check(m.expected==PARENT and m.width==1024 and m.layers==24,'parent')
    heads=np.concatenate([np.column_stack([m.tensor('heads.'+name+s) for s in ('.weight','.bias')])
                          for name in HEADS])
    check(tuple(HEADS)==('PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN'),'heads')
    base=heads[8]
    prefix=y[:,:8].copy()
    h0,s0,seed,e0,_=physical(m,encode_cases(prefix,0),None,heads)
    traces=[trace(t[:8],s) for t,s in zip(times,s0)]
    edits=[build(base,h,s,z,u) for h,s,z,u in zip(h0,s0,traces,prefix)]
    pack=persist(np.array([v[0] for v in edits]))
    cert=[v[2] for v in edits]
    original_credit=np.asarray([[r[0] for r in v[1]] for v in edits],dtype='<i8')
    eligibility=np.asarray([[r[1] for r in v[1]] for v in edits],dtype='<i8')
    old_read=np.stack([qrows(h,r) for h,r in zip(h0,pack)])
    # The frozen suffix reaches the forward computation only after the reread.
    suffix=encode_cases(y[:,8:].copy(),8)
    h1,s1,last,e1,hidden=physical(m,suffix,seed,heads)
    posterior=np.stack([qrows(h,r) for h,r in zip(h1,pack)])
    check(np.array_equal(posterior[:,:,1],s1[:,:,8]),'no feedback')
    facts=inspect(base,pack,cert,h0,h1,(s0,s1),old_read,posterior)
    fp=np.matmul(hidden,pack[:,:,:-1].transpose(0,2,1))+pack[:,None,:,-1]
    peak=float(np.max(np.abs(fp.astype(float)-posterior/Q)))
    check(max(e0,e1,peak)<1e-4,'F32 envelope')
    child=Stem(weights)
    child.patch=pack[0,0]
    child.expected=None
    h,raw,done=child.forward(suffix,seed)
    check(len(child.used)==208 and np.array_equal(h,hidden) and np.array_equal(done,last),'child hidden')
    physical_heads=np.concatenate([np.column_stack([child.tensor('heads.'+name+s)
                                   for s in ('.weight','.bias')]) for name in HEADS])
    revised=heads.copy()
    revised[8]=pack[0,0]
    check(np.array_equal(revised,physical_heads),'physical edit mask')
    actual=s1.copy()
    actual[:,:,8]=posterior[:,:,0]
    check(np.array_equal(qrows(q24(h[0]),physical_heads),actual[0]),'full independent forward')
    check(np.allclose(raw['PRED'][0,:,0],posterior[0,:,0]/Q,atol=1e-4,rtol=0),'output')
    post_trace=[trace(t[8:],v) for t,v in zip(times,actual)]
    forecasts={key:posterior[:,:7,i]/Q for i,key in enumerate(ARMS)}
    forecasts.update(controls(y,forecasts['empty']))
    truth=y[:,9:16]
    main=summarize(repos,truth,forecasts)
    primary=all(main['comparisons'][a]['passes'] for a in ARMS[1:5])
    extras=all(item['passes'] for item in main['comparisons'].values())
    varied=np.ptp(y,axis=1)>0
    variable=summarize(np.array(repos)[varied].tolist(),truth[varied],{a:v[varied] for a,v in forecasts.items()})
    return dict(protocol=PLAN,panels=PINS,authority=False,online=False,withheld_window=False,
        primary_pass=primary,additional_value_pass=extras,evaluation=main,nonconstant_16=variable,
        raw_counts={a:properties(v) for a,v in forecasts.items()},writes=facts,
        physical=dict(parent=m.receipt(),child0_sha256=child.last_digest,integer_full_match=True,
            parent_peak_f32_integer=max(e0,e1),patched_peak_f32_integer=peak,
            eligibility=sha(eligibility.tobytes()),raw_credit=sha(original_credit.tobytes()),
            parent_q24_heads=sha(np.concatenate((s0,s1),axis=1).tobytes()),
            parent_hidden_q24=sha(np.concatenate((h0,h1),axis=1).tobytes()),patches_f32=sha(pack.tobytes()),
            row_bytes=4100,group_bytes=132,all_patch_bytes=pack.nbytes,posterior=sha(posterior.tobytes()),
            q61_parent=sha(json.dumps(traces,separators=(',',':')).encode()),
            q61_successor=sha(json.dumps(post_trace,separators=(',',':')).encode()),
            all_bounds_checked=True,whole_stream_positions=1472))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('weights',type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.repo,a.weights),sort_keys=True,indent=2))
