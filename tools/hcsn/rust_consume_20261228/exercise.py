"""Per-event Rust SharedEncoderOwnerV1 and seven CellHeadV1 objects, CPU only."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess
from time import monotonic

import numpy as np

if __package__:
    from ..device_readout_20261228.device import prepare,panel_input,CPU
    from ..device_readout_20261228.emit import HEADS,SIZES,basis,dig
    from ..standalone_20261228.hcsn import proposals

UNIT=1<<24


def quant(x):
    if not (np.abs(x)<=8.).all():
        raise ValueError('Q24 range')
    return np.rint(x.astype(float)*UNIT).astype('<i8')


def oracle(h,w,b):
    ww,bb = quant(w),quant(b)
    maximum = int(np.max(abs(ww)))*int(np.max(abs(h)))*h.shape[-1]+int(np.max(abs(bb)))*UNIT
    if maximum>=1<<63:
        raise ArithmeticError('int64 insufficient')
    raw = h@ww.T+bb*UNIT
    return np.sign(raw)*(np.abs(raw)//UNIT)


def reference(inputs,params,n):
    cpu = CPU()
    def linear(x,k):
        return cpu.linear(x,*params[k])
    h=linear(inputs,'input_projection')
    for j in range(n):
        name='blocks.'+str(j)+'.'
        z=cpu.norm(h)
        y,_=cpu.renewal(linear(z,name+'drive'),linear(z,name+'time'))
        blend=cpu.join(y,linear(z,name+'gate'),0.)
        h=cpu.join(h,linear(blend,name+'out'),n**-.5)
    return h[0],{k:linear(h[0],'heads.'+k) for k in HEADS}


def write_weights(params,path):
    md=sha256()
    with path.open('xb') as handle:
        for pair in params.values():
            for x in pair:
                if x.dtype!='<f4' or not x.flags.c_contiguous:
                    raise ValueError('layout')
                handle.write(x.data)
                md.update(x.data)
    return md.hexdigest()


def exercise(binary,folder,record):
    size=record['size']
    d,n=SIZES[size]
    folder.mkdir()
    t0=monotonic()
    params,facts=prepare(size,record,basis(d))
    x,legal=panel_input(record['outcomes'])
    if dig(x)!=record['inputs']:
        raise ValueError('input')
    q=quant(x[:1])
    h,ref=reference((q.astype(float)/UNIT).astype('<f4'),params,n)
    heads={k:params['heads.'+k] for k in HEADS}
    weights=folder/'weight.f32'
    digest=write_weights(params,weights)
    del params
    if weights.stat().st_size!=4*facts['parameters']:
        raise ValueError('width')
    src,dst=folder/'events.i64',folder/'results.i64'
    q.tofile(src)
    t1=monotonic()
    p=subprocess.run([str(binary),str(d),str(n),str(weights),digest,str(src),str(dst)],
                     capture_output=True,text=True,timeout=470)
    t2=monotonic()
    if p.returncode:
        raise RuntimeError((p.returncode,p.stderr[-900:]))
    weights.unlink()
    buf=np.fromfile(dst,dtype='<i8').reshape(16,d+28)
    hidden=buf[:,:d]
    scores={k:buf[:,d+4*j:d+4*j+4] for j,k in enumerate(HEADS)}
    exact={k:oracle(hidden,*heads[k]) for k in HEADS}
    if not all(np.array_equal(scores[k],exact[k]) for k in HEADS):
        raise ArithmeticError('Rust head integer discrepancy')
    a=proposals(scores,legal[0])
    b=proposals(ref,legal[0])
    peakh=float(np.max(abs(hidden/UNIT-h)))
    errors={k:float(np.max(abs(scores[k]/UNIT-ref[k]))) for k in HEADS}
    changes=np.flatnonzero(a!=b).tolist()
    return dict(size=size,weight_sha256=digest,parameter_count=facts['parameters'],
                inputs=dig(q),output=dig(buf),integer_verified=448,hidden=peakh,heads=errors,
                rust=p.stdout.strip(),decisions=a.tolist(),different=changes,
                passed=not changes and max(peakh,*errors.values())<=1.e-4,
                seconds=dict(prepare=t1-t0,actual_rust_with_io=t2-t1))
