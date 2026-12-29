"""Physical F32 propagation. No label array is constructed by this program."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import resource
import sys
from time import perf_counter_ns

import numpy as np
from field import (BLOCKS,D,L,SITES,SIZE,check_repo,parent,name,install,require,dig,file_hash,basis)
from probe import verify_block
from tools.hcsn.intent77_20261228.field import fetch,features,physical,paired,apply,directly
from tools.hcsn.intent77_20261228.evaluate import TEST
from tools.hcsn.intent77_20261228.write import open_patch
from tools.hcsn.renewal_evidence_20261228.runtime import scan,linear

BUILD='3853076e46be39d809558b51a8c33abc28ef8adccfea8d7267f307480af3481f'
KEYS={name(i,k) for k in SITES for i in BLOCKS}
EXPERIMENTS={
    'full':(0,set()),'parent':(0,KEYS),
    **{f'no_block_{j}':(j,{name(j,k) for k in SITES}) for j in BLOCKS},
    'no_sources':(17,{name(j,k) for j in (5,11) for k in SITES}),
    **{f'no_out_{j}':(j,{name(j,'out')}) for j in BLOCKS},
    'no_drive_17':(17,{name(17,'drive')}),
    'no_time_17':(17,{name(17,'time')}),
    'cut_code':(17,set()),
}


def reg(args):
    check_repo(args.repo)
    require(file_hash(args.report/'BUILD.json')==BUILD,'frozen build')
    data=json.loads((args.report/'BUILD.json').read_bytes())['manifest']
    require(file_hash(args.report/'PLAN.md')==data['plan'] and
            file_hash(Path(__file__).with_name('field.py'))==data['script'],'frozen design')
    require(set(data['patches'])==KEYS,'write set')
    return data


def first(m,repo,prior,c,x):
    folder=repo/'research/hcsn_intent77_20261228'
    pins=json.loads((folder/'installed.json').read_bytes())[SIZE]
    expected=json.loads((folder/'scored.json').read_bytes())
    require(dig(x)==expected['features'],'input features')
    old={k:m.pair('blocks.0.'+k) for k in ('drive','time')}
    require(all(dig(w)==pins[k]['parent_tensor'] for k,(w,b) in old.items()),'first-layer baseline')
    p=open_patch(prior,SIZE,pins)
    apply(old,p)
    require(all(dig(w)==pins[k]['post_tensor'] for k,(w,b) in old.items()),'first-layer edit')
    scores={}
    costs={}
    t=perf_counter_ns()
    scores['first']=paired(*physical(x,c,old))
    costs['first']=perf_counter_ns()-t
    t=perf_counter_ns()
    scores['compact']=paired(*directly(x))
    costs['compact']=perf_counter_ns()-t
    require(expected['scales'][SIZE]['scores']==dig(scores['first']),'frozen scores')
    return scores,costs


def propagate(m,c,unique,initial,record,patch,variant,cache):
    start,skip=EXPERIMENTS[variant]
    h=initial.copy() if not start else cache[('parent' if variant=='no_sources' else 'full',start)].copy()
    snapshots=[]
    trace=[]
    applied=[]
    for j in range(start,L):
        if variant=='full' and j in BLOCKS or variant=='parent' and j==17:
            cache[variant,j]=h.copy()
        if variant=='cut_code' and j==17:
            code=c[:,848:922]
            t=h[:,0].astype(float)
            h=(t-(t@code)@code.T).astype('<f4')[:,None,:]
        old={}
        current={}
        for k in SITES:
            key=name(j,k)
            w,b=m.pair(key[:-7])
            if key in KEYS and key not in skip:
                old[k]=w.copy(),b
                install(w,j,k,patch,record['patches'][key])
                applied.append(key)
            current[k]=w,b
        z=h/np.sqrt((h*h).mean(axis=-1,keepdims=True)+m.cfg.rms_eps)
        pre={k:linear(z,*current[k]) for k in ('drive','time','gate')}
        boundary,_=scan(pre['drive'],pre['time'])
        mixed=boundary/(1+np.exp(-pre['gate']))
        after=h+m.cfg.effective_residual_scale*linear(mixed,*current['out'])
        require(after.dtype=='<f4' and np.isfinite(after).all(),'finite F32 hidden')
        if variant=='full' and j in BLOCKS:
            snapshots.append(verify_block(j,c,old,current,h,z,pre,mixed,after,unique))
        h=after
        trace.append(dig(h))
    if variant in ('full','parent'):
        require(m.used=={k for k in m.tensors if k.startswith('blocks.')} and
                m.modified=={'blocks.0.drive.weight'},'body coverage')
    scores=h[:,0]@c[:,922:999]
    require(scores.shape==(len(unique),77) and np.isfinite(scores).all(),'readout')
    return scores,dict(snapshots=snapshots,trace=trace,final=dig(h),reused_blocks=start,
                       applied_suffix=applied,skipped=sorted(skip),cut=variant=='cut_code')


def run(args):
    record=reg(args)
    # The pinned CSV also contains answers. Only the first column is retained here.
    lines=csv.reader(io.StringIO(fetch(args.data/'test.csv',TEST).decode('utf-8-sig')))
    require(next(lines)[0].lower()=='text','header')
    x=features([row[0] for row in lines])
    unique,index=np.unique(x,return_inverse=True,axis=0)
    index=index.ravel()
    require(np.array_equal(unique[index],x),'exact grouping')
    c=basis(D)
    initial=(np.sqrt(D/75.)*(unique@c[:,773:848].T)).astype('<f4')[:,None,:]
    cache={}
    details={}
    with parent(args.models,args.installed) as m:
        scores,costs=first(m,args.repo,args.prior,c,x)
        for key in EXPERIMENTS:
            m.used.clear()
            m.modified.clear()
            timer=perf_counter_ns()
            result,audit=propagate(m,c,unique,initial,record,args.patch,key,cache)
            scores[key]=result[index]
            costs[key]=perf_counter_ns()-timer
            details[key]=audit
            print(key,costs[key],file=sys.stderr,flush=True)
    with args.output.open('xb') as fp:
        np.savez(fp,**scores)
    report=dict(model=record['edited'],build=BUILD,inputs=dig(x),distinct=dig(unique),
                groups=len(unique),positions=len(x),initial=dig(initial),
                non_readout_tensors=L*8,words_per_query=L*4*(D*D+D),
                body_macs_per_distinct=L*4*D*D,projection_macs_per_distinct=77*D,
                score_sha256={k:dig(v) for k,v in scores.items()},cost_ns=costs,details=details,
                max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                script=file_hash(Path(__file__)),probe=file_hash(Path(__file__).with_name('probe.py')))
    print(json.dumps(report,indent=2,allow_nan=False,sort_keys=True))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('repo','report','models','installed','patch','prior','data','output'):
        p.add_argument(k,type=Path)
    run(p.parse_args())
