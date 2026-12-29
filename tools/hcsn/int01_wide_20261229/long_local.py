"""One read per packed F32 tensor. Evaluate each layer over the entire ordered probe."""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import os
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'int01_live_20261229'))
from live_job import canonical
from build_peer import build,SIZES,need,sha,checked
from normalize import validate,FRAMES,Q
from long_inputs import LENGTH,inputs


def local(repo,assets,size,*,tile=None,observer=None):
    for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:
        os.environ[k]='1'
    worker,ids=build(repo,assets,size)
    # Check pinned public numerical sources only.
    validate(repo,json.loads(checked(repo/f'research/hcsn_physical_frames_20261229/{size}.json',FRAMES[size])))
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.physical_frames_20261229.run import Track,readouts,state_id,rss
    from tools.hcsn.forward_panel_20261229.commit import quant
    from tools.hcsn.standalone_20261228.hcsn import HEADS,normalize,renewal
    import numpy as np
    start=time.perf_counter_ns()
    model=Track(assets,size)
    child=Track(assets,size,successes=3)
    model.stream_hash=sha256()
    model.physical={}
    child.physical={}
    X=inputs()
    def block(key):
        return [model.tensor(key+'.'+k) for k in ('weight','bias')]
    def affine(x,pair):
        w,b=pair
        if tile is None:
            return (np.sum(np.multiply(w,x[0,0],dtype=np.float64),axis=-1)+b)[None,None,:]
        # Keep the full contiguous width in each reduction. Split output rows only.
        out=np.empty(len(w),dtype=np.float64)
        scratch=np.empty((tile,w.shape[1]),dtype=np.float64)
        for j in range(0,len(w),tile):
            part=w[j:j+tile]
            tmp=scratch[:len(part)]
            np.multiply(part,x[0,0],dtype=np.float64,out=tmp)
            np.sum(tmp,axis=-1,out=out[j:j+tile])
        return (out+b)[None,None,:]
    states=np.empty((LENGTH,model.layers,2,1,model.width),dtype='<f4')
    proj=block('input_projection')
    h=[affine(np.array(row,dtype=np.float32)[None,None,:]/np.float32(Q),proj) for row in X]
    for layer in range(model.layers):
        prefix='blocks.'+str(layer)+'.'
        pairs=[block(prefix+k) for k in ('drive','time','gate','out')]
        for i in range(LENGTH):
            z=normalize(h[i])
            drive,clock,gate=[affine(z,pair) for pair in pairs[:3]]
            value,states[i,layer]=renewal(drive,clock,None if i==0 else states[i-1,layer])
            delta=affine(value/(1+np.exp(-gate)),pairs[3])
            h[i] += (model.layers**-.5)*delta
        del pairs
    child.stream_hash=model.stream_hash.copy()
    for row in [model,child]:
        for role in HEADS:
            for k in ['weight','bias']:
                row.tensor(f'heads.{role}.'+k)
    need(model.used==set(model.tensors) and model.modified==set(model.edited),'coverage')
    records=[]
    forecast=[0]*8
    for i in range(LENGTH):
        g,t=divmod(i,LENGTH//2)
        runtime=[model,child][g]
        hidden=h[i].astype('<f4')
        scores,heads=readouts(runtime,quant(hidden[0,0]))
        if observer is not None:
            observer(i,model,child,quant(hidden[0,0]),scores,readouts)
        w=runtime.stream_hash.hexdigest()
        need([w,heads]==ids[g],'physical ids')
        future=[2*n-Q for n in scores[8:12]]+scores[4:8]
        need(max(map(abs,scores+future))<=8*Q,'domain')
        records.append(dict(generation=g+1,index=t+1,heads=heads,weights=w,scores_q24=scores,
                            prediction_q24=forecast,before=state_id(None if i==0 else states[i-1],forecast),
                            after=state_id(states[i],future),hidden=sha(hidden.tobytes()),state=sha(states[i].tobytes())))
        forecast=future
    return dict(size=size,numpy=np.__version__,owner=False,independent_layer_scan=True,
                inputs_sha256=sha(canonical(X)),records=records,peak_bytes=rss('VmHWM'),
                elapsed_micros=(time.perf_counter_ns()-start+999)//1000)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('assets',type=Path)
    p.add_argument('size',choices=SIZES)
    a=p.parse_args()
    print(json.dumps(local(a.repo,a.assets,a.size),separators=(',',':'),sort_keys=True))
