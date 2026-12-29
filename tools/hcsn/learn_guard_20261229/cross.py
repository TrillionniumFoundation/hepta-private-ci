"""Audit data from the C++ implementation without calling the Python update rule."""
from pathlib import Path
import argparse
from collections import Counter
from fractions import Fraction
from io import BytesIO
import json
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

from replay import OUT,ARMS,read,controls,encode_cases,sha,check,Q
import numpy as np
from verify import metrics,expected

HERE=Path(__file__).resolve().parent
FLAGS=['-Wall','-Wextra','-Werror','-std=c++17','-O2','-ffp-contract=off']


def execute(data):
    with TemporaryDirectory() as td:
        binary=Path(td)/'audit'
        subprocess.run(['g++',*FLAGS,str(HERE/'cross.cpp'),'-o',str(binary)],check=True)
        proc=subprocess.run([str(binary)],input=data,check=True,stdout=subprocess.PIPE)
    return BytesIO(proc.stdout)


def take(output,kind,shape):
    n=int(np.prod(shape))
    data=output.read(n*np.dtype(kind).itemsize)
    return np.frombuffer(data,dtype=kind,count=n).reshape(shape)


def trace128(output):
    return [[int.from_bytes(output.read(16),'little',signed=True) for _ in range(28)] for _ in range(8)]


def cross(repo,weights,additional=None):
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.stem_host_20261228.model import Stem
    from tools.hcsn.standalone_20261228.hcsn import HEADS
    target=json.loads((OUT/'RESULT.json').read_bytes())
    repos,times,y=read(repo)
    model=Stem(weights)
    matrices=np.concatenate([np.column_stack([model.tensor('heads.'+head+s)
                for s in ['.weight','.bias']]) for head in HEADS])
    check(matrices.shape==(28,1025) and matrices.dtype==np.float32,'F32 source')
    x0=encode_cases(y[:,:8],0)
    x1=encode_cases(y[:,8:],8)
    h0,_,seed=model.forward(x0)
    h1,_,_=model.forward(x1,seed)
    h=np.concatenate((h0,h1),axis=1)
    check(model.receipt()==target['physical']['parent'],'trunk')
    # No suffix labels. Both generations' F32 hidden values are provided for
    # reading the head and evaluating every proposed row and local certificate.
    data=bytearray(matrices.tobytes())
    for t,ys,hidden in zip(times,y,h):
        data.extend(ys[:8].astype('u1').tobytes())
        data.extend(struct.pack('<16q',*t))
        data.extend(hidden.tobytes())
    output=execute(data)
    pre,post=[],[]
    rows=np.empty((92,8,1025),dtype='<f4')
    inputs=np.empty((92,16,28),dtype='<i8')
    e=np.empty((92,7,7,33),dtype='<i8')
    updates=np.empty((92,7,33),dtype='<i8')
    posterior=np.empty((92,8,8),dtype='<i8')
    shifts=np.empty((92,7),dtype='<i8')
    bounds=np.empty_like(shifts)
    for n in range(92):
        inputs[n]=take(output,'<i8',(16,28))
        pre.append(trace128(output))
        for i in range(8):
            if i<7:
                e[n,i]=take(output,'<i8',(7,33))
                updates[n,i]=take(output,'<i8',(33,))
                shifts[n,i],bounds[n,i]=struct.unpack('<qq',output.read(16))
            rows[n,i]=take(output,'<f4',(1025,))
        posterior[n]=take(output,'<i8',(8,8))
        post.append(trace128(output))
    check(not output.read(),'trailing output')
    traces={name:sha(json.dumps(values,separators=(',',':')).encode())
            for name,values in [('q61_parent',pre),('q61_successor',post)]}
    for key,value in dict(parent_q24_heads=inputs,patches_f32=rows,eligibility=e,
                          raw_credit=updates,posterior=posterior).items():
        traces[key]=sha(value.tobytes())
    for key,v in traces.items():
        check(target['physical'][key]==v,key)
    for k,name in enumerate(ARMS[:7]):
        hist=dict(Counter('no-op' if v<0 else str(v) for v in shifts[:,k]))
        check(hist==target['writes'][name]['exponent_histogram'],'common scaling')
        check(max(bounds[:,k])==target['writes'][name]['maximum_universal_q24'],'absolute bound')
    extra=controls(y,posterior[:,:7,1]/Q)
    cases=[]
    for n,repository in enumerate(repos):
        preds={key:[Fraction(int(q),Q) for q in posterior[n,:7,k]] for k,key in enumerate(ARMS)}
        preds.update({key:[Fraction(float(z)) for z in v[n]] for key,v in extra.items()})
        cases.append(dict(repo=repository,y=y[n].tolist(),predictions=preds))
    expected(metrics(cases),target['evaluation'])
    expected(metrics([r for r in cases if len(set(r['y']))==2]),target['nonconstant_16'])
    if additional:
        additional(repos,y,matrices,h,inputs,pre,e,updates,shifts,bounds,rows,posterior)
    return dict(source=sha((HERE/'cross.cpp').read_bytes()),flags=FLAGS,input_sha256=sha(data),
        digests=traces,prefix_and_child_q61=92*16*28,head_scalars=92*16*28,
        matched_eligibility=92*7*7*33,matched_group_updates=92*7*33,
        matched_patch_f32=92*8*1025,matched_posterior=92*8*8,
        exact_brier_means_verified=True,extra_controls='shared Python read-only forecasts',
        full_trunk_in_cpp=False,authority=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo',type=Path)
    parser.add_argument('weights',type=Path)
    args=parser.parse_args()
    print(json.dumps(cross(args.repo,args.weights),sort_keys=True,indent=2))
