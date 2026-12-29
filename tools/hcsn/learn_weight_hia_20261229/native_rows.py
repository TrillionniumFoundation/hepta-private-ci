"""Apply native-generated F32 weights to the fixed three-width transfer experiment."""
from collections import Counter
from hashlib import sha256
import argparse
import gzip
import json
import math
import os
from pathlib import Path
import resource
import sys
from tempfile import TemporaryDirectory
import time

from packer import (Native,PLAN,PARENT,HERE,TR,OUT,REF,GRID,LANES,evidence,state_masses,np,
                    sha,check,Q)
from transport import (selected,STEPS,PINS,cache,row,centered,SCALE)
sys.path.insert(0,str(TR))
from audit import validate


def branches(model,inputs,state,expected):
    hidden,heads,terminal=model.forward(inputs,state)
    check(model.last_digest==expected and len(model.used)==len(model.checked)==16+8*model.layers,
          'model fingerprint')
    return hidden[:,0].reshape(2,LANES,model.width),np.concatenate(list(heads.values()),axis=2),terminal


def output(acts,rows,program,n):
    p=np.empty((LANES,4),dtype='<f4')
    for j,(h,k) in enumerate(((0,0),(1,1),(1,2),(0,2))):
        p[:,j]=np.sum(acts[h]*rows[k,:,:-1],axis=1,dtype='<f4')+rows[k,:,-1]
    check(all(v.flags.c_contiguous for v in (p,acts,rows)),'storage')
    ref=program.proof(acts.ctypes.data,rows.ctypes.data,p.ctypes.data,n,LANES)
    check(0<=ref<1e-5,'long double')
    return p,ref


def experiment(key,path,original,frames,program,folder):
    from tools.hcsn.standalone_20261228.hcsn import dct_modes
    n,layers,expected=PINS[key]
    model=cache(path,key,program.bridge)
    check((model.width,model.layers,model.expected)==(n,layers,expected),'width')
    L=math.sqrt(n)/8
    U=model.tensor('input_projection.weight')[:,4:16].astype(float)
    D=dct_modes(n,range(32,40)).T
    uc=np.ascontiguousarray(np.rint(U/(2*L*L)*GRID),dtype='<i8')
    dc=np.zeros((n,12),dtype='<i8')
    dc[:,:8]=np.rint(D/L*GRID)
    limit=8/Q*float(abs(D/L).max())+3/GRID+1.e-15
    api=program.api
    check(api.rinfo==original['hia']['read'] and api.winfo==original['hia']['write'],'native source')
    initial=row([1]*12)[0]
    fixed=[initial]*LANES
    state_rows=[initial]*(3*LANES)
    moved=Counter()
    adjusted=Counter()
    hashes={k:sha256() for k in ('q48','inputs','native','beta','rows','outputs','states','hidden','heads',
                                 'state_masses','directions','packed','packed_outputs','grid')}
    rows_changed=np.zeros(3,'i8')
    values_changed=np.zeros(3,'i8')
    output_changed=np.zeros(4,'i8')
    written=0
    max_gap=max_shift=readout_gap=reference_gap=0.
    scalar_gap=0.
    state=None
    for t,(sample,target,x,b,reset,beta,issued) in enumerate(frames):
        api.stats.clear()
        native=np.empty(LANES,dtype='<i8')
        for i in range(LANES):
            fixed[i]=api.move(fixed[i],tuple(map(int,target[i])))
            native[i]=api.read(fixed[i],centered(x[i]))
        moved.update(api.stats)
        q=np.asarray(fixed,dtype='<u8')
        check(np.array_equal(.5+native.astype(float)/SCALE,b),'readout identity')
        coeff=np.stack([np.zeros_like(beta),reset,beta])
        mass,signs=state_masses(coeff)
        api.stats.clear()
        for i,v in enumerate(mass.reshape(-1,12)):
            state_rows[i]=api.move(state_rows[i],tuple(map(int,v)))
        adjusted.update(api.stats)
        extra=np.asarray(state_rows,dtype='<u8').reshape(3,LANES,12)
        packed,grid=program.materialize(uc,dc,q,extra,signs)
        stage=folder/'active.f32'
        with stage.open('wb') as f:
            check(f.write(packed.tobytes())==packed.nbytes,'write')
            f.flush()
            os.fsync(f.fileno())
        actual=np.fromfile(stage,dtype='<f4').reshape(packed.shape)
        check(actual.tobytes()==packed.tobytes() and np.all(actual[:,:,-1]==.5),'physical artifact')
        written+=actual.nbytes
        # Only after writing and rereading native bytes, construct the previous F64 reference.
        ref=np.full_like(actual,.5)
        raw=(q.astype(float)/Q@U.T)/(2*L*L)+(coeff@D.T)/L
        ref[:,:,:-1]=raw
        max_gap=max(max_gap,float(np.max(abs(grid.astype(float)/GRID-raw))))
        max_shift=max(max_shift,float(np.max(abs(ref-actual))))
        changed=ref.view('<u4')!=actual.view('<u4')
        rows_changed+=np.any(changed,axis=2).sum(axis=1)
        values_changed+=changed.sum(axis=(1,2))
        batch=np.concatenate([sample,sample],axis=0)
        if state is not None:state[:,:,LANES:]=.5
        acts,heads,state=branches(model,batch,state,expected)
        physical,peak=output(acts,actual,program,n)
        prior,prior_peak=output(acts,ref,program,n)
        scalar_gap=max(scalar_gap,peak)
        reference_gap=max(reference_gap,prior_peak)
        output_changed+=(physical.view('<u4')!=prior.view('<u4')).sum(axis=0)
        readout_gap=max(readout_gap,float(np.max(abs(physical-prior))))
        for k,v in [('q48',q),('inputs',batch),('native',native),('beta',coeff),('rows',ref),
                    ('outputs',prior),('states',state),('hidden',acts),('heads',heads),
                    ('state_masses',extra),('directions',signs),('packed',actual),
                    ('packed_outputs',physical),('grid',grid)]:
            hashes[k].update(v.tobytes())
        print(key,'native step',t+1,file=sys.stderr,flush=True)
    check(dict(moved)==original['hia']['update'],'same twelve-slot transitions')
    api.stats.clear()
    for k,v in enumerate(fixed):fixed[k]=api.move(v,initial)
    check(fixed==[initial]*LANES and dict(api.stats)==original['hia']['restore'],'fixed restore')
    base_restore=dict(api.stats)
    api.stats.clear()
    for k,v in enumerate(state_rows):state_rows[k]=api.move(v,initial)
    check(state_rows==[initial]*(3*LANES),'state restore')
    state_restore=dict(api.stats)
    verified={k:h.hexdigest() for k,h in hashes.items()}
    for k,g in original['hashes'].items():check(verified[k]==g,'replay '+k)
    check(written==original['wrote_bytes'] and max_gap<=limit,'Q62 budget')
    positions=STEPS*LANES*3
    return dict(parent=model.receipt(),size=key,width=n,rows=positions,updated_bytes=written,
                logical_bytes=original['logical_bytes'],physical_values=STEPS*LANES*4,
                mix_calls_weights=2*positions*n,mix_calls_base=STEPS*LANES,packed_words=positions*(n+1),
                original_writes=dict(moved),original_restore=base_restore,
                state_writes=dict(adjusted),state_restore=state_restore,
                signed_state_lanes=3*LANES,raw_limit=limit,peak_q62_error=max_gap,
                changed_rows=rows_changed.tolist(),changed_scalars=values_changed.tolist(),max_weight_gap=max_shift,
                changed_outputs=output_changed.tolist(),max_output_gap=readout_gap,
                scalar_peak=scalar_gap,reference_scalar_peak=reference_gap,hashes=verified)



def run(repo,weights,inputs,private):
    sys.path.insert(0,str(repo.resolve()))
    check(sha((OUT/'PLAN.md').read_bytes())==PLAN and sha(REF.read_bytes())==PARENT,'inputs')
    result=json.loads(REF.read_bytes())
    validate(result)
    with TemporaryDirectory() as d:
        folder=Path(d)
        if (inputs/'hour.csv').is_file():
            root=inputs
        else:
            root=folder
            for fname in ('hour.csv','lf.csv'):
                with gzip.open(inputs/(fname+'.gz'),'rb') as f:
                    raw=f.read(2*1024**2)
                    check(not f.read(1),'input size')
                (folder/fname).write_bytes(raw)
        frames=selected(root,private)
        program=Native(repo,folder)
        tests=evidence(program.word,program.program)
        summaries={key:experiment(key,weights,result['sizes'][key],frames,program,folder) for key in PINS}
        for k in ('state_masses','directions','q48','inputs','native','beta'):
            check(len({v['hashes'][k] for v in summaries.values()})==1,'common '+k)
        counts={k:sum(v[k] for v in summaries.values()) for k in
                ('rows','updated_bytes','logical_bytes','physical_values','mix_calls_weights','mix_calls_base','packed_words')}
        return dict(plan=PLAN,reference=PARENT,bridge=sha((HERE/'bridge.cpp').read_bytes()),
                    packer=sha((HERE/'packer.py').read_bytes()),code=sha(Path(__file__).read_bytes()),
                    native=program.artifact,prior_mix=program.api.rinfo,writer=program.api.winfo,diagnostic=tests,
                    sizes=summaries,total=counts,scored_as_new_data=False,production=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','weights','inputs','private'):cli.add_argument(name,type=Path)
    a=cli.parse_args()
    start=time.monotonic()
    print(json.dumps(run(a.repo,a.weights,a.inputs,a.private),sort_keys=True,indent=2,allow_nan=False))
    print(json.dumps(dict(elapsed=round(time.monotonic()-start,4),
                          peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)),file=sys.stderr)
