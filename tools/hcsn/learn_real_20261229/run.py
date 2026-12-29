"""Causal replay of previously reported Actions streams, CPU only."""
import os
for _key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[_key]='1'

import argparse
from datetime import datetime
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import numpy as np

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_learn_real_20261229'
PINS={
 'online_cell_20261228':'fb65fc1a328662a672f7bef9c340536cc50183801ddcb41f70cdcc1c2ad7612a',
 'frequency_transfer_20261228':'6a4aef62981063a8306e8658d0410face5721aac23195509d5c6c2f5f8d1e011',
 'brier_guard_20261228/reserve':'d211952f8e68b2fb744a0fd5c3026d2499e647bfc9ea3ce582102a81bd413771'}
FROZEN='41189e78c7b1678f5f5784f705b70691964cb54ad3471b8b9721c89c8cc15f2d'
PARENT='d3968a3fe59cae347683c3e441c0467b9b0d0de8e66408de8850ff232b1c2a66'
ARMS=['paired','reverse','wrong','empty','bias','instant']
Q=1<<24
F=1<<37
TAU=3_600_000_000
TOL=1e-10


def sha(raw):
    return sha256(raw).hexdigest()


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def read_panels(root):
    check(sha((OUT/'PLAN.md').read_bytes())==FROZEN,'protocol')
    rows=[]
    for (key,expected),num in zip(PINS.items(),[17,33,42]):
        raw=(Path(root)/'research'/('hcsn_'+key)/'panel.json').read_bytes()
        check(sha(raw)==expected,'panel identity')
        panel=json.loads(raw)
        check(len(panel)==num,'panel size')
        rows.extend(panel)
    check(len(set(s['repo'] for s in rows))==28,'repos')
    check(len(set((s['repo'],s['workflow']) for s in rows))==92,'streams')
    used=set()
    times=[]
    for s in rows:
        check(len(s['run_ids'])==len(s['t'])==len(s['y'])>=16,'cardinality')
        ids=s['run_ids'][:16]
        check(len(set(ids))==16 and used.isdisjoint(ids),'run overlap')
        used.update(ids)
        t=list(map(datetime.fromisoformat,s['t'][:16]))
        check(all(a<b for a,b in zip(t,t[1:])),'timestamp')
        times.append([int((v-t[0]).total_seconds()*1_000_000)+10 for v in t])
        check(all(type(x) is int and x in [0,1] for x in s['y'][:16]),'not binary')
    return [s['repo'] for s in rows],times,np.array([s['y'][:16] for s in rows],dtype='<i8')


def mul(x,y):
    return round(Fraction(int(x)*int(y),Q))


def clip(x):
    return max(0,min(int(x),Q))


def trace(times,scores):
    check(len(times)==len(scores)==8,'exact segment')
    state=[]
    for k,drive in enumerate(scores):
        check(len(drive)==28 and all(abs(int(v))<=8*Q for v in drive),'drive dimension')
        z=[int(v)*F for v in drive]
        if k:
            dt=times[k]-times[k-1]
            check(dt>0,'trace clock')
            z=[int(Fraction(TAU*u+dt*v,TAU+dt)) for u,v in zip(state[-1],z)]
        state.append(z)
    return state


def train(outcome,head,state):
    check(len(outcome)==len(head)==len(state)==8,'prefix')
    raw=[clip(v[8]) for v in head[:7]]
    errors=[int(y)*Q-p for y,p in zip(outcome[1:],raw)]
    slow=[2*clip(int(Fraction(z[8],F)))-Q for z in state[:7]]
    deltas=[]
    for arm in ARMS:
        g=slow if arm!='instant' else [2*p-Q for p in raw]
        if arm=='bias':
            g=[0]*7
        e={'wrong':[-v for v in errors],'reverse':errors[::-1],'empty':[]}.get(arm,errors)
        def group(eligibility):
            s=sum(mul(mul(v,Q//8),r) for v,r in zip(eligibility,e))
            return max(-Q//4,min(s,Q//4))
        deltas.append([group([Q]*7),group(g)])
    check(deltas[2]==[-v for v in deltas[0]] and deltas[3]==[0,0],'controls')
    return deltas


def edit(base,delta):
    a,b=[int(v)/Q for v in delta]
    check(max(abs(a),abs(b))<=.25 and base.shape==(1025,),'bounded affine')
    row=(1.+2.*b)*base.astype(float)
    row[-1]=row[-1]+a-b
    return row.astype('<f4')


def materialize(base,deltas):
    check(len(deltas)==92 and all(len(x)==len(ARMS) for x in deltas),'edit table')
    expected=np.array([[edit(base,c) for c in group] for group in deltas])
    with TemporaryDirectory() as folder:
        path=Path(folder)/'pred.f32'
        with path.open('xb') as out:
            out.write(expected.tobytes())
            out.flush()
            os.fsync(out.fileno())
        raw=path.read_bytes()
        check(raw==expected.tobytes(),'disk round-trip')
        rows=np.frombuffer(raw,dtype='<f4').reshape(expected.shape)
    check(np.array_equal(rows[:,3],np.broadcast_to(base,(len(rows),1025))),'empty feedback')
    return rows


def summarize(repos,truth,forecasts):
    check(truth.shape==(len(repos),7),'target count')
    def group_means(loss):
        return np.asarray([loss[np.equal(repos,key)].mean() for key in sorted(set(repos))])
    scores={}
    means={}
    for k,value in forecasts.items():
        check(value.shape==truth.shape and np.isfinite(value).all(),'response')
        pred=value.clip(0,1)
        loss=(pred-truth)**2
        avg=group_means(loss.mean(1))
        risk=group_means(.5*np.log(np.exp(2*loss).mean(1)))
        means[k]=avg
        scores[k]=dict(brier=float(avg.mean()),risk=float(risk.mean()),
            success_as_failure=int(((pred<.5)&(truth==1)).sum()),
            failure_as_success=int(((pred>=.5)&(truth==0)).sum()),
            clipped=int((value!=pred).sum()))
    comparisons={}
    for k,avg in means.items():
        if k=='paired':
            continue
        gain=avg-means['paired']
        worst=float((gain.sum()-gain.max())/(len(gain)-1)) if len(gain)>1 else 0
        wins=int((gain>TOL).sum())
        comparisons[k]=dict(gain=float(gain.mean()),win=wins,tie=int((abs(gain)<=TOL).sum()),
            loss=int((gain < -TOL).sum()),min_drop_one=worst,
            passes=bool(gain.mean()>TOL and wins*2>len(gain) and worst>TOL))
    return dict(repos=len(set(repos)),streams=len(repos),targets=truth.size,
                failures=int((truth==0).sum()),scores=scores,comparisons=comparisons)


def encode_cases(outcomes,offset):
    from tools.hcsn.rust_consume_20261228.exercise import panel_input,quant
    check(outcomes.shape==(92,8) and offset in [0,8],'segment')
    def make(other):
        rows=[]
        for y in outcomes.tolist():
            s=[other]*16
            s[offset:offset+8]=y
            frame=panel_input([s]*8)[0][0]
            rows.append(frame[offset:offset+8])
        return quant(np.stack(rows))
    x=make(0)
    check(np.array_equal(x,make(1)),'outside segment can influence input')
    return (x.astype(float)/Q).astype('<f4')


def qrows(hidden,table):
    from tools.hcsn.rust_consume_20261228.exercise import oracle
    return oracle(hidden,table[:,:-1],table[:,-1])


def physical(model,x,initial,heads):
    from tools.hcsn.rust_consume_20261228.exercise import quant
    from tools.hcsn.standalone_20261228.hcsn import HEADS
    h,a,final=model.forward(x,initial)
    check(model.last_digest==PARENT and len(model.used)==208,'parent')
    z=quant(h)
    raw=np.concatenate([a[name] for name in HEADS],axis=-1)
    scores=qrows(z,heads)
    check(raw.shape==scores.shape==(92,8,28),'head map')
    return z,scores,final,float(np.abs(raw.astype(float)-scores/Q).max()),h


def wire(hidden,heads,times,y,scores,deltas,readout,parent_states,child_states,patches):
    # Integer hidden vectors and the original 28 F32 rows. No repository name,
    # run identifier, absolute timestamp or other metadata enters this file.
    unique={}
    ids=[]
    for vector in hidden.reshape(-1,1024):
        key=vector.astype('<i4').tobytes()
        ids.append(unique.setdefault(key,len(unique)))
    header=struct.pack('<8s32sH',b'Q61HCSN1',bytes.fromhex(PARENT),len(unique))
    packet=bytearray(header+heads.tobytes()+b''.join(unique))
    for n in range(92):
        for j in range(16):
            packet.extend(struct.pack('<QBH',times[n][j],int(y[n,j]),ids[n*16+j]))
            packet.extend(scores[n,j].astype('<i4').tobytes())
        packet.extend(np.asarray(deltas[n],dtype='<i4').tobytes())
        packet.extend(readout[n].astype('<i4').tobytes())
        for state in (parent_states[n],child_states[n]):
            packet.extend(b''.join(int(value).to_bytes(16,'little',signed=True) for row in state for value in row))
        packet.extend(patches[n,0].tobytes())
    return bytes(packet),len(unique)


def run(repo,weights,export=None):
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.stem_host_20261228.model import Stem
    from tools.hcsn.standalone_20261228.hcsn import HEADS
    from tools.hcsn.rust_consume_20261228.exercise import quant
    check(tuple(HEADS)==('PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN'),'head order')
    repos,times,outcomes=read_panels(repo)
    m=Stem(weights,'0.1B','first')
    check(m.expected==PARENT and m.width==1024 and m.layers==24,'base model')
    heads=np.concatenate([np.column_stack([m.tensor('heads.'+name+ext) for ext in ('.weight','.bias')])
                          for name in HEADS])
    check(heads.shape==(28,1025) and heads.dtype==np.float32,'packed rows')
    prefix=outcomes[:,:8].copy()
    x=encode_cases(prefix,0)
    h0,s0,seed,e0,_=physical(m,x,None,heads)
    states=[trace(t[:8],s) for t,s in zip(times,s0)]
    changes=[train(y,s,v) for y,s,v in zip(prefix,s0,states)]
    patches=materialize(heads[8],changes)
    check(np.array_equal(encode_cases(prefix,0),x),'prefix replay')
    check(patches.tobytes()==materialize(heads[8],[train(y,s,trace(t[:8],s))
            for y,s,t in zip(prefix,s0,times)]).tobytes(),'durable child')
    # Only after edits are sealed do the suffix inputs reach the recurrent model.
    z=encode_cases(outcomes[:,8:].copy(),8)
    h1,s1,terminal,e1,hidden=physical(m,z,seed,heads)
    parent=m.receipt()
    updated=np.stack([qrows(h,row) for h,row in zip(h1,patches)])
    check(np.array_equal(updated[:,:,3],s1[:,:,8]),'no feedback')
    fp=np.matmul(hidden,patches[:,:,:-1].transpose(0,2,1))+patches[:,None,:,-1]
    peak=float(np.max(np.abs(fp.astype(float)-updated/Q)))
    check(max(e0,e1,peak)<1e-4,'Q24 to F32 tolerance')
    # Reload the first registered stream's affine child into the complete model.
    # Forward exactly the same batch shape, using only stream zero for that comparison.
    child=Stem(weights,'0.1B','first')
    child.patch=patches[0,0]
    child.expected=None
    u,r,v=child.forward(z,seed)
    check(len(child.used)==208 and np.array_equal(terminal,v) and np.array_equal(hidden,u),'hidden drift')
    joined=np.concatenate([r[k] for k in HEADS],axis=-1)
    check(np.allclose(joined[0,:,8],updated[0,:,0]/Q,atol=1e-4,rtol=0),'child reread')
    child_heads=heads.copy()
    child_heads[8]=child.patch
    full=qrows(quant(u[0]),child_heads)
    actual=s1.copy()
    actual[:,:,8]=updated[:,:,0]
    check(np.array_equal(full,actual[0]),'integer patch replay')
    for k in HEADS:
        g=np.column_stack([child.tensor('heads.'+k+e) for e in ('.weight','.bias')])
        i=4*HEADS.index(k)
        check(np.array_equal(g,child_heads[i:i+4]),'unchanged rows')
    child_states=[trace(t[8:],s) for t,s in zip(times,actual)]
    all_hidden=np.concatenate([h0,h1],axis=1)
    all_scores=np.concatenate([s0,s1],axis=1)
    packet,count=wire(all_hidden,heads,times,outcomes,all_scores,changes,updated,states,child_states,patches)
    if export:
        with export.open('xb') as dest:
            dest.write(packet)
    forecasts={k:updated[:,:7,i]/Q for i,k in enumerate(ARMS)}
    laplace=(outcomes[:,:8].sum(axis=1,keepdims=True)+1)/10
    forecasts.update(last=outcomes[:,8:15],fixed=np.repeat(laplace,7,axis=1),
                     running=(1+outcomes.cumsum(axis=1)[:,8:15])/np.arange(11,18),
                     half=(forecasts['empty']+laplace)/2)
    truth=outcomes[:,9:16]
    main=summarize(repos,truth,forecasts)
    primary=all(main['comparisons'][name]['passes'] for name in ['reverse','wrong','empty'])
    secondary=all(entry['passes'] for entry in main['comparisons'].values())
    mixed=np.ptp(outcomes,axis=1)>0
    variable=summarize(np.asarray(repos)[mixed].tolist(),truth[mixed],
                       {k:v[mixed] for k,v in forecasts.items()})
    changed=(patches.view('<u4')!=heads[8].view('<u4')).sum(axis=2)
    materialized={key:dict(scalars=int(row.sum()),streams=int((row>0).sum()),
                differs_from_paired=int((patches[:,ix]!=patches[:,0]).any(axis=1).sum()))
                for ix,(key,row) in enumerate(zip(ARMS,changed.T))}
    return dict(plan_sha256=FROZEN,parent=parent,panels=PINS,
            physical=dict(prefix_q24=sha(s0.tobytes()),all_parent_heads_q24=sha(all_scores.tobytes()),
                prefix_state=sha(seed.tobytes()),head_rows_f32=sha(heads.tobytes()),
                hidden_q24=sha(all_hidden.tobytes()),patches_f32=sha(patches.tobytes()),
                child0_stream_sha256=child.last_digest,child0_unchanged_hidden=True,
                child0_full_integer_match=True,child0_row_sha256=sha(child.patch),
                child0_model_scalars=parent['parameters'],packet_sha256=sha(packet),packet_bytes=len(packet),
                unique_vectors=count,row_bytes=4100,materialized=materialized,observed_output_rows=92*16,
                parent_peak_f32_integer=max(e0,e1),patched_peak_f32_integer=peak),
            evaluation=main,nonconstant_16=variable,
            primary_pass=primary,additional_value_pass=secondary,online=False,authority=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo',type=Path)
    parser.add_argument('weights',type=Path)
    parser.add_argument('--local-packet',type=Path,help='Temporary unbundled Rust replay input')
    args=parser.parse_args()
    print(json.dumps(run(args.repo,args.weights,args.local_packet),indent=2,sort_keys=True))
