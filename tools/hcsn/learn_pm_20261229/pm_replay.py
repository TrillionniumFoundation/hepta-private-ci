"""Reconstruct every physical output with a read-only tensor cache and scalar C++ check."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import ctypes as C
import json
import subprocess
import sys
from pm import (HERE,N,STRIDE,WINDOW,Corrections,PARENT,cache_model,transform,row,Q,
                row_block,hints,clamp,check,sha,np)
from pm_score import readback,causal_probes
from independent import FLAGS


def second(repo,weights,inputs,private,receipt):
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.standalone_20261228.hcsn import Model,dct_modes,encode
    meta,z,raw,mask,y,p=readback(inputs,private,receipt)
    _,filled=causal_probes(inputs,z,meta)
    model=cache_model(weights)
    check(model.expected==PARENT,'parent')
    U=model.tensor('input_projection.weight')[:,4:16].astype(float)
    D=dct_modes(1024,np.arange(32,40)).T
    digest={k:sha256() for k in ('masses','inputs','states','memory','rows','heads','physical','corrections')}
    history=Corrections()
    state=None
    previous=np.zeros(3)
    frozen=None
    checkpoints=0
    maximum=0.
    scalar_count=0
    rebuilt=0
    with TemporaryDirectory() as tmp:
        so=Path(tmp)/'affine.so'
        src=Path(__file__).with_suffix('.cpp')
        subprocess.run(['g++',*FLAGS,'-fPIC','-shared',str(src),'-o',str(so)],check=True)
        native=C.CDLL(str(so))
        audit=native.audit
        audit.argtypes=(C.c_void_p,)*3
        audit.restype=C.c_double
        for j in range(N):
            data=filled[j*STRIDE:j*STRIDE+WINDOW]
            pair=np.stack([data,data])
            center=pair.mean(axis=1)[0]
            scale=np.sqrt(pair.var(axis=1)+1e-8)[0]
            hours=(2*transform(data[-STRIDE:],center,scale)-1)[:,[0,1,2,4]]
            x=p[j,:,:12]
            b=p[j,:,18]
            q=np.asarray([row(np.maximum(v,2.**-80))[0] for v in z[j,:,12:24]],dtype='<u8')
            m,cheap,corrections,beta=history.start(j,hints(x,b,previous),hours,b)
            check(np.array_equal(m,z[j,:,24:40]) and np.array_equal(cheap[:,2],z[j,:,70]),'input streams')
            rows=row_block(q,U,D,m,corrections,beta)
            frame=np.zeros((3,25,16),dtype='<f4')
            frame[:,:,:4]=hours
            frame[:,-1,4:]=2*x-1
            encoded=encode(frame)
            # The issuer hashes all tensors on all calls. This independent replay uses the
            # standalone forward on the same read-only arrays between full boundary checks.
            results=[]
            for batch,prior in ((encoded,state),(encoded[:,-1:].copy(),None)):
                if j in (0,N-1) or j%256==0:
                    values=model.forward(batch,prior)
                    check(model.last_digest==PARENT,'complete stream')
                    checkpoints+=1
                else:
                    values=Model.forward(model,batch,prior)
                check(len(model.cache)==len(model.used)==208 and set(model.cache)==model.used,'coverage')
                if frozen is None:frozen={k:id(v) for k,v in model.cache.items()}
                check(all(id(a)==frozen[k] and not a.flags.writeable for k,a in model.cache.items()),'frozen')
                results.append(values)
            (hidden,heads,state),(reset,rheads,_)=results
            acts=np.stack([hidden[:,-1],reset[:,-1]])
            f=acts.astype(float)@D/4.
            check(np.array_equal(f[0],z[j,:,48:56]) and np.array_equal(f[1],z[j,:,40:48]),'state coordinates')
            surrogate,alpha,delta,analytic=history.predictions(f[1],f[0])
            check(np.array_equal(np.column_stack([surrogate,alpha,delta]),z[j,:,56:70]),'correction')
            predictions=np.empty((3,4),'<f4')
            for a,(s,i) in enumerate(((0,0),(1,1),(1,2),(0,2))):
                predictions[:,a]=np.sum(acts[s]*rows[i,:,:-1],axis=1,dtype='<f4')+rows[i,:,-1]
            check(np.array_equal(clamp(predictions),p[j,:,24:]),'readout')
            check(all(v.flags.c_contiguous for v in (acts,rows,predictions)),'layout')
            discrepancy=audit(acts.ctypes.data,rows.ctypes.data,predictions.ctypes.data)
            check(0<=discrepancy<1e-5,'scalar')
            maximum=max(maximum,discrepancy)
            scalar_count+=predictions.size
            rebuilt+=rows.nbytes
            history.close(j,y[j],mask[j])
            previous=np.where(mask[j],y[j]-b,0.)
            for k,v in [('masses',q),('inputs',encoded),('states',state),('memory',acts),('rows',rows),
                        ('physical',predictions),('corrections',np.column_stack([m,alpha,delta]))]:
                digest[k].update(v.tobytes())
            for group in (heads,rheads):digest['heads'].update(np.concatenate(list(group.values()),axis=2).tobytes())
            if j%100==0 or j+1==N:print('verified',j+1,file=sys.stderr,flush=True)
    hashes={k:v.hexdigest() for k,v in digest.items()}
    for k,v in hashes.items():check(meta['digest'][k]==v,k)
    return dict(issue=sha(receipt.read_bytes()),cpp=sha(src.read_bytes()),reproduced=hashes,
                parent=model.receipt(),checkpoints=checkpoints,full_forwards=2*N,scalar_predictions=scalar_count,
                computed_patch_bytes=rebuilt,peak_long_double_discrepancy=maximum,
                independent_neural_implementation=False,reran_hia=False,production=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','weights','inputs','private','receipt'):cli.add_argument(name,type=Path)
    a=cli.parse_args()
    print(json.dumps(second(a.repo,a.weights,a.inputs,a.private,a.receipt),indent=2,sort_keys=True,allow_nan=False))
