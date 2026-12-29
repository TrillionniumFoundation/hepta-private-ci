"""Engineering replay of sealed Bike coefficients through three actual first-mode backbones."""
import argparse
import ctypes as C
import gzip
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import math
import os
import resource
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_learn_transfer_20261229'
SIZES=HERE.parent/'learn_sizes_20261229'
BIKE=HERE.parent/'learn_bike_20261229'
RECEIPT=HERE.parents[2]/'research/hcsn_learn_bike_20261229/ISSUED.json'
sys.path[:0]=[str(SIZES),str(BIKE)]
from sizes import PINS,cache
from bike import (check,np,sha,S,N,row,centered,hints,Readout,HIA,Q,SCALE,clamp)
from assess import unpack
from independent import FLAGS

PLAN='f65bf8769c84f460c7e71c17e62a3f56f4631535f34a40dd0ccb8aed79cc5cae'
ISSUE='3103bbdabe8c267f66520f8be78f8484340cd434859c62d3b2e37774aeddf87f'
STARTS=(0,62,332,664)
STEPS=4
LANES=84


def selected(inputs,private):
    from tools.hcsn.standalone_20261228.hcsn import encode
    check(sha(RECEIPT.read_bytes())==ISSUE and sha((OUT/'PLAN.md').read_bytes())==PLAN,'evidence')
    if (private/'sealed.bin').is_file():
        data=unpack(inputs,private,RECEIPT)
    else:
        with TemporaryDirectory() as tmp:
            with gzip.open(private/'sealed.bin.gz','rb') as f:
                raw=f.read(8*1024**2)
                check(not f.read(1),'archive')
            check(sha(raw)==json.loads(RECEIPT.read_bytes())['receipt']['stream'],'compressed trace')
            (Path(tmp)/'sealed.bin').write_bytes(raw)
            data=unpack(inputs,Path(tmp),RECEIPT)
    meta,z,_,y,p=data
    readers=[Readout(n) for n in (4,8,8,8)]
    previous=np.zeros(S)
    smooth=np.zeros(S+(2,4))
    hashes={k:sha256() for k in ('inputs','masses','readout')}
    ids={i+j for i in STARTS for j in range(STEPS)}
    retain={}
    for j in range(N):
        x=p[j,...,:12]
        b=p[j,...,18]
        w=z[j,...,12:24].reshape(21,12)
        q=np.asarray([row(np.maximum(a,2.**-80))[0] for a in w],dtype='<u8')
        r=hints(x,b,previous)
        smooth+=np.array([.5,.125])[:,None]*(r[...,None,:]-smooth)
        features=np.concatenate([r,2*x-1],axis=-1).reshape(21,16).astype('<f4')
        batch=encode(np.tile(features,(2,1)))[:,None]
        beta=[a.get() for a in readers]
        for k,v in [('inputs',batch),('masses',q),('readout',np.concatenate(beta,axis=-1))]:
            hashes[k].update(v.tobytes())
        if j in ids:
            retain[j]=[batch[:21],q,x.reshape(21,12),b.reshape(21),
                       beta[2].reshape(21,8),beta[3].reshape(21,8),p[j,...,22:].reshape(21,4)]
        previous=y[j]-b
        for v,rho in zip([r,smooth.reshape(*S,8),z[j,...,24:32],z[j,...,32:40]],readers,strict=True):
            rho.learn(v,previous)
    check(all(v.hexdigest()==meta['digest'][k] for k,v in hashes.items()),'all original frames')
    check(set(retain)==ids,'selection')
    return [[np.concatenate([retain[start+j][i] for start in STARTS]) for i in range(7)] for j in range(STEPS)]


def score(repo,weights,inputs,private,key,reference=None):
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.standalone_20261228.hcsn import dct_modes
    check(sha((SIZES/'sizes.py').read_bytes())=='bb2b6c7a7e62147305f3637c7c352351f18b0ca0fae7b3d3a6a0e9a1d052523b'
          and sha((SIZES/'roll.cpp').read_bytes())=='f25dd0861f179d2dc29b80d78bf3651b8234a11da4ad96eaf30e4e1e87484e15','matrix source')
    batches=selected(inputs,private)
    n,layers,parent=PINS[key]
    L=math.sqrt(n)/8
    digests={k:sha256() for k in ('q48','native','inputs','beta','rows','outputs','states','heads','hidden')}
    state=None
    anchor=row([1]*12)[0]
    masses=[anchor]*LANES
    altered=np.zeros(3,'i8')
    unchanged=np.zeros(3,'i8')
    written=0
    energy_error=0.
    numerical=0.
    predictions=[]
    reconstruction=[]
    reset_gap=origin_gap=0.
    with TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        library=tmp/'verify.so'
        cmd=['g++',*FLAGS,'-shared','-fPIC',str(SIZES/'roll.cpp'),str(HERE/'transport.cpp'),'-o',str(library)]
        subprocess.run(cmd,check=True)
        obj=C.CDLL(str(library))
        proof=obj.proof
        proof.argtypes=[C.c_void_p]*3+[C.c_int]*2
        proof.restype=C.c_double
        model=cache(weights,key,obj)
        check((model.width,model.layers,model.expected)==PINS[key],'model')
        U=model.tensor('input_projection.weight')[:,4:16].astype(float)
        D=dct_modes(n,range(32,40)).T
        A=np.column_stack([U/L,D])
        gram=float(np.max(abs(A.T@A-np.eye(20))))
        check(gram<1e-6,'orthogonality')
        api=HIA(repo,tmp)
        old=np.append(model.tensor('heads.PRED.weight')[0],model.tensor('heads.PRED.bias')[0]).astype('<f4')
        previous=np.broadcast_to(old,(3,LANES,n+1))
        for t,(sample,target,x,b,beta_reset,beta,issued) in enumerate(batches):
            native=np.empty(LANES,'<i8')
            for lane in range(LANES):
                masses[lane]=api.move(masses[lane],tuple(map(int,target[lane])))
                native[lane]=api.read(masses[lane],centered(x[lane]))
            q=np.array(masses,dtype='<u8')
            check(np.array_equal(native.astype(float)/SCALE+.5,b),'native prediction')
            w=q.astype(float)/Q
            coeff=np.stack([np.zeros_like(beta),beta_reset,beta])
            expected=(w@U.T)/(2*L*L)
            candidate=np.full((3,LANES,n+1),.5,dtype='<f4')
            candidate[:,:,:-1]=expected+(coeff@D.T)/L
            path=tmp/'w.f32'
            with path.open('wb') as f:
                check(f.write(candidate.tobytes())==candidate.nbytes,'materialization')
                f.flush()
                os.fsync(f.fileno())
            rows=np.fromfile(path,dtype='<f4').reshape(3,LANES,n+1)
            check(rows.tobytes()==candidate.tobytes(),'round trip')
            edits=(rows.view('<u4')!=previous.view('<u4')).sum(axis=-1)
            altered+=edits.sum(axis=-1)
            unchanged+=(edits==0).sum(axis=-1)
            previous=rows
            written+=rows.nbytes
            actual=(rows[:,:,:-1].astype(float)**2).sum(axis=-1)*L*L
            identity=(w*w).sum(axis=-1)/4+(coeff*coeff).sum(axis=-1)
            energy_error=max(energy_error,float(np.max(abs(actual-identity))))
            encoded=np.concatenate([sample,sample],axis=0)
            if state is not None:state[:,:,LANES:]=.5
            hidden,heads,state=model.forward(encoded,state)
            check(model.last_digest==parent and len(model.used)==len(model.checked)==8*layers+16 and
                  state.shape==(layers,2,2*LANES,n),'complete stream')
            acts=hidden[:,0].reshape(2,LANES,n)
            if t==0:check(np.array_equal(acts[0],acts[1]),'equal initialization')
            output=np.empty((LANES,4),dtype='<f4')
            ideal=np.empty((LANES,4))
            features=(acts.astype(float)@D)/L
            for j,(m,k) in enumerate(((0,0),(1,1),(1,2),(0,2))):
                output[:,j]=np.sum(acts[m]*rows[k,:,:-1],axis=1,dtype='<f4')+rows[k,:,-1]
                ideal[:,j]=b+np.sum(features[m]*coeff[k],axis=1)
            check(all(v.flags.c_contiguous for v in (acts,rows,output)),'layout')
            error=proof(acts.ctypes.data,rows.ctypes.data,output.ctypes.data,n,LANES)
            check(0<=error<1.e-5,'dot discrepancy')
            numerical=max(numerical,error)
            predictions.append(output)
            reconstruction.append(output-ideal)
            reset_gap=max(reset_gap,float(np.max(abs(clamp(output[:,1:3])-issued[:,1:3]))))
            origin_gap=max(origin_gap,float(np.max(abs(clamp(output[:21])-issued[:21]))))
            for k,v in [('q48',q),('native',native),('inputs',encoded),('beta',coeff),('rows',rows),
                        ('outputs',output),('states',state),('heads',np.concatenate(list(heads.values()),axis=2)),
                        ('hidden',acts)]:
                digests[k].update(v.tobytes())
            print(key,'step',t+1,file=sys.stderr,flush=True)
        evidence=dict(api.stats)
        api.stats.clear()
        for i,v in enumerate(masses):masses[i]=api.move(v,anchor)
        check(masses==[anchor]*LANES,'restored')
        output=np.stack(predictions)
        discrepancy=np.stack(reconstruction)
        if reference is None:
            check(key=='0.1B' and max(origin_gap,reset_gap)<1e-5,'anchor outputs')
            reference=output
        difference=abs(output.astype(float)-reference)
        check(energy_error<1.e-6 and len(model.checked)==len(model.tensors),'energy')
        result=dict(plan=PLAN,issue=ISSUE,size=key,width=n,layers=layers,parent=model.receipt(),starts=STARTS,steps=STEPS,
                    readout_order=['direct','reset','reset_same','physical'],
                    control_history='fixed_0.1B',rows=3*LANES*STEPS,scalar_predictions=4*LANES*STEPS,
                    wrote_bytes=written,logical_bytes=4*STEPS*model.receipt()['parameters'],
                    changed_scalars=altered.tolist(),unchanged_rows=unchanged.tolist(),
                    orthogonality=gram,energy_error=energy_error,scalar_peak=numerical,
                    archived_reset_peak=reset_gap,archived_initial_block_peak=origin_gap,
                    hidden_decomposition_max=abs(discrepancy).max(axis=(0,1)).tolist(),
                    versus_small_peak=difference.max(axis=(0,1)).tolist(),
                    versus_small_mean=difference.mean(axis=(0,1)).tolist(),
                    hia=dict(read=api.rinfo,write=api.winfo,update=evidence,restore=dict(api.stats),restored=len(masses)),
                    hashes={k:v.hexdigest() for k,v in digests.items()},publication='engineering_only',production=False)
        return result,output



def run(repo,weights,inputs,private):
    traces={}
    reference=None
    for key in PINS:
        result,values=score(repo,weights,inputs,private,key,reference)
        if reference is None:reference=values
        traces[key]=result
    for k in ('inputs','beta','q48','native'):
        check(len({s['hashes'][k] for s in traces.values()})==1,k)
    return dict(plan=PLAN,issue=ISSUE,cpp=sha((HERE/'transport.cpp').read_bytes()),
                code=sha(Path(__file__).read_bytes()),sizes=traces,
                tensors=sum(s['parent']['tensors'] for s in traces.values()),
                totals={k:sum(s[k] for s in traces.values()) for k in ('logical_bytes','wrote_bytes','scalar_predictions','rows')},
                same_width_independent_inputs=True,observed_labels_reused=True,scored_as_new_data=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for key in ('repo','weights','inputs','private'):cli.add_argument(key,type=Path)
    args=cli.parse_args()
    start=time.monotonic()
    print(json.dumps(run(args.repo,args.weights,args.inputs,args.private),sort_keys=True,indent=2,allow_nan=False))
    print(json.dumps(dict(peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          seconds=round(time.monotonic()-start,4))),file=sys.stderr)
