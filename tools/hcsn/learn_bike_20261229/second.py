"""Post-hoc byte-for-byte model replay and scalar reduction checks, without refitting credit."""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import argparse
import ctypes as C
import json
import subprocess
import sys

from bike import (ETT,N,PARENT,check,np,sha,row,Q,S,cache_model,clamp)
from assess import unpack
from independent import FLAGS


def replay(repo,weights,inputs,private,receipt):
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.standalone_20261228.hcsn import dct_modes,encode
    meta,z,_,y,p=unpack(inputs,private,receipt)
    model=cache_model(weights)
    check(model.expected==PARENT,'parent')
    U=model.tensor('input_projection.weight')[:,4:16].astype(float)
    D=dct_modes(1024,np.arange(32,40)).T
    state=None
    digest={k:sha256() for k in ('inputs','states','heads','memory','readout','rows','physical','masses')}
    size=0
    scalars=0
    peak=0.
    before=0.
    previous=np.zeros(S)
    smoothed=np.zeros(S+(2,4))
    G=[np.broadcast_to(4*np.eye(n),S+(n,n)).copy() for n in (4,8,8,8)]
    rhs=[np.zeros(S+(n,)) for n in (4,8,8,8)]
    with TemporaryDirectory() as d:
        cpp=Path(__file__).with_suffix('.cpp')
        so=Path(d)/'native.so'
        subprocess.run(['g++',*FLAGS,'-shared','-fPIC',str(cpp),'-o',str(so)],check=True)
        native=C.CDLL(str(so))
        observe=native.observe
        observe.restype=C.c_double
        observe.argtypes=(C.c_void_p,)*3
        for i in range(N):
            b=p[i,...,18]
            w=z[i,...,12:24].reshape(21,12)
            q=np.array([row(np.maximum(v,2.**-80))[0] for v in w],dtype='<u8')
            current=np.stack([p[i,...,0]-.5,p[i,...,3]-b,p[i,...,7]-b,previous],axis=-1)
            r=np.clip(2*current,-1.,1.)
            smoothed+=(r[...,None,:]-smoothed)*np.array([.5,.125])[:,None]
            features=np.concatenate([r,2*p[i,...,:12]-1],axis=-1).reshape(21,16).astype('<f4')
            batch=encode(np.concatenate([features,features]))[:,None]
            if state is not None:state[:,:,21:,:]=.5
            hidden,heads,state=model.forward(batch,state)
            check(model.last_digest==PARENT and len(model.used)==208,'complete network')
            acts=hidden[:,0].reshape(2,21,1024)
            f=(acts.astype(float)@D/4).reshape(2,*S,8)
            check(np.array_equal(z[i,...,24:32],f[1]) and np.array_equal(z[i,...,32:40],f[0]),'DCT')
            beta=[]
            for cov,v in zip(G,rhs,strict=True):
                u=np.linalg.solve(cov,v[...,None])[...,0]
                beta.append(u/np.maximum(1.,4*abs(u).sum(axis=-1,keepdims=True)))
            main=q.astype(float)/Q@U.T/32.
            rows=np.full((3,21,1025),.5,dtype='<f4')
            rows[0,:,:-1]=main
            for n,k in enumerate((2,3),1):
                rows[n,:,:-1]=main+beta[k].reshape(21,8)@D.T/4
            check(rows.flags.c_contiguous and acts.flags.c_contiguous,'storage')
            predictions=np.empty((21,4),dtype='<f4')
            for k,(m,n) in enumerate(((0,0),(1,1),(1,2),(0,2))):
                predictions[:,k]=np.sum(acts[m]*rows[n,:,:-1],axis=1,dtype='<f4')+rows[n,:,-1]
            difference=observe(acts.ctypes.data,rows.ctypes.data,predictions.ctypes.data)
            check(0<=difference<1e-5,'independent scalar reduction')
            peak=max(peak,difference)
            check(np.array_equal(p[i,...,22:],clamp(predictions).reshape(*S,4)),'issued prediction')
            before=max(before,float(np.max(abs(rows[2,:,:-1].astype(float)-main))))
            for k,v in [('masses',q),('inputs',batch),('states',state[:,:,:21]),
                        ('heads',np.concatenate(list(heads.values()),axis=2)),('memory',acts),
                        ('readout',np.concatenate(beta,axis=-1)),('rows',rows),('physical',predictions)]:
                digest[k].update(v.tobytes())
            previous=y[i]-b
            for j,g in enumerate([r,smoothed.reshape(*S,8),f[1],f[0]]):
                G[j]+=g[...,None]*g[...,None,:]
                rhs[j]+=g*previous[...,None]
            size+=rows.nbytes
            scalars+=predictions.size
            if i%100==0 or i+1==N:print('verified',i+1,file=sys.stderr,flush=True)
    rebuilt={k:v.hexdigest() for k,v in digest.items()}
    check(all(meta['digest'][k]==v for k,v in rebuilt.items()),'full replay')
    return dict(receipt=sha(receipt.read_bytes()),forward=model.receipt(),batches=N,sha256=rebuilt,
                logical_bytes=N*4*model.receipt()['parameters'],reconstructed_bytes=size,
                cpp=sha(cpp.read_bytes()),independent_scalar_predictions=scalars,max_readout_error=peak,
                largest_main_weight_shift=before,independent_backbone=False,production=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','weights','inputs','private','receipt'):
        cli.add_argument(name,type=Path)
    x=cli.parse_args()
    print(json.dumps(replay(x.repo,x.weights,x.inputs,x.private,x.receipt),indent=2,sort_keys=True,allow_nan=False))
