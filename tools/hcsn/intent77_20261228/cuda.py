"""Build a GPU-only inference check for edited first-layer pairs. No category texts leave the host."""
import argparse
import base64
import inspect
import json
from pathlib import Path
import zlib
import numpy as np

if __package__:
    from . import field
    from .field import SIZES,ROWS,FIRST,WIDTH,dig,features,design,trunk
    from .grid import snap
    from .write import source
    from .evaluate import acquire
    from ..device_readout_20261228 import device,emit
    from ..standalone_20261228 import hcsn


def zip_words(a):
    return base64.b64encode(zlib.compress(a.tobytes(),9)).decode()


def compute(job):
    size=job['size']
    d=SIZES[size][0]
    x=np.zeros((job['n'],WIDTH))
    data=np.frombuffer(zlib.decompress(base64.b64decode(job['features'])),dtype='u1')
    x[:,:-1]=np.unpackbits(data,count=len(x)*(WIDTH-1)).reshape(len(x),WIDTH-1)
    x[:,-1]=np.sqrt(WIDTH-(x*x).sum(axis=1))
    require(dig(x)==job['x'],'feature mismatch')
    c=basis(d)
    factors=np.frombuffer(zlib.decompress(base64.b64decode(job['factor'])),dtype='<f4').reshape(4,d)
    base=trunk(size,c,factors)
    patch,stats=design(size,base,c)
    names=('drive','time')
    identity={k:dig(patch[k]) for k in names}
    for k in names:
        if dig(base[k][0])!=job['pins'][k]['parent_tensor'] or identity[k]!=job['pins'][k]['after']:
            raise ValueError(('physical edit mismatch',k,identity[k]))
    # Evaluation begins here. No device result is used to generate coefficients.
    h=((d/WIDTH)**.5*x@c[:,FIRST:FIRST+WIDTH].T).astype('<f4')
    require(dig(h)==job['projected'],'input projection drift')
    with tempfile.TemporaryDirectory() as tmp:
        gpu=GPU(Path(tmp),cu)
        z=gpu.norm(h)
        a,b=[gpu.linear(z,patch[k],base[k][1][ROWS]).reshape(-1,77,2) for k in names]
        def readout(u,v):
            y,s=gpu.renewal(u.reshape(-1,1,154),v.reshape(-1,1,154))
            require(((s>=0)&(s<=1)).all(),'states')
            return y[:,0,::2]-y[:,0,1::2]
        direct=readout(a,b)
        # Quantization of activations on CPU, both nonlinear evaluations on device.
        qa,qb=snap(a,b)
        fixed=readout(qa,qb)
        gpu.lib.finish()
    require(np.isfinite(direct).all() and np.isfinite(fixed).all(),'readout')
    return dict(size=size,cublas=gpu.version,n=len(x),features=dig(x),weights=identity,
        input=dig(h),drive=dig(a),clock=dig(b),canonical_drive=dig(qa),canonical_clock=dig(qb),
        max_drive=float(abs(a-qa).max()),max_clock=float(abs(b-qb).max()),
        direct_sha=dig(direct),fixed_sha=dig(fixed),
        direct=zip_words(np.argmax(direct,axis=1).astype('u1')),
        fixed=zip_words(np.argmax(fixed,axis=1).astype('u1')))


def package(path,data,drive,pins,size):
    names,text,_=acquire(data)
    x=features(text)
    c,_=source(drive,size)
    d=len(c)
    y=((d/WIDTH)**.5*x@c[:,FIRST:FIRST+WIDTH].T).astype('<f4')
    job=dict(n=len(x),features=zip_words(np.packbits(x[:,:-1].astype('u1'))),
             size=size,pins=pins[size],x=dig(x),projected=dig(y),
             factor=zip_words(np.load(drive/size/'factors.npy',allow_pickle=False)))
    cu=Path(device.__file__).with_name('forward.cu').read_text()
    payload=[inspect.getsource(emit),inspect.getsource(hcsn.normalize),inspect.getsource(hcsn.renewal),
             inspect.getsource(device),'cu='+repr(cu),'ROWS=np.array('+repr(ROWS.tolist())+')',
             'FIRST='+str(FIRST),'WIDTH='+str(WIDTH),
             'def rules(): return [np.array(x) for x in '+repr([v.tolist() for v in field.rules()])+']']
    for fn in (trunk,design,snap,zip_words,compute):
        payload.append(inspect.getsource(fn))
    payload.append('job='+repr(job))
    payload.append('print(json.dumps(compute(job),allow_nan=False),flush=True)')
    body='\n'.join(payload)+'\n'
    compile(body,'intent_device','exec')
    path.write_text(body)


if __package__ and __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('data','drive','installed','out'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    pins=json.loads(a.installed.read_bytes())
    a.out.mkdir(exist_ok=True)
    for size in SIZES:
        package(a.out/('intent_'+size+'.py'),a.data,a.drive,pins,size)
