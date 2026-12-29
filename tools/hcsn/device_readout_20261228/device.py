"""Device harness. Standalone packaging supplies NumPy reference and CPU emitter."""
import base64
import ctypes as ct
import json
from pathlib import Path
import subprocess
import tempfile
from time import monotonic
import zlib

import numpy as np

if __package__:
    from .emit import SIZES,HEADS,CONTRAST,emit,basis,dig,install,aggregate
    from ..standalone_20261228.hcsn import renewal,levels,normalize,proposals,encode


def require(ok,message):
    if not ok:
        raise ValueError(message)


class GPU:
    def __init__(self,out,source):
        src = out/'forward.cu'
        src.write_text(source)
        dll = out/'forward.so'
        subprocess.run(['nvcc','-std=c++17','-O2','--fmad=false','-arch=sm_80','-Xcompiler',
                        '-fPIC','--shared',str(src),'-lcublas','-o',str(dll)],check=True,cwd=out)
        self.lib = ct.CDLL(str(dll))
        I,A = ct.c_int,np.ctypeslib.ndpointer(dtype='<f4',flags='C_CONTIGUOUS')
        for name,types in [('linear',[I,I,I,A,A,A,A]),('norm',[I,I,A,A]),('renewal',[I,I,I,A,A,A,A]),
                           ('join',[I,ct.c_float,A,A,A]),('finish',[])]:
            fn = getattr(self.lib,name)
            fn.argtypes = types
            fn.restype = None
        self.version = self.lib.start()
        require(self.version>0,'device busy')

    def linear(self,x,w,b):
        y = np.empty((*x.shape[:-1],len(w)),'<f4')
        require(x.shape[-1]==w.shape[1] and b.shape==(len(w),),'affine')
        self.lib.linear(x.size//x.shape[-1],len(w),x.shape[-1],x,w,b,y)
        return y

    def norm(self,x):
        y = np.empty_like(x)
        self.lib.norm(x.size//x.shape[-1],x.shape[-1],x,y)
        return y

    def renewal(self,x,clock):
        require(x.shape==clock.shape,'clock')
        y = np.empty_like(x)
        states = np.empty((2,len(x),x.shape[-1]),'<f4')
        self.lib.renewal(*x.shape,x,clock,y,states)
        return y,states

    def join(self,a,b,scale):
        require(a.shape==b.shape,'residual')
        y = np.empty_like(a)
        self.lib.join(a.size,scale,a,b,y)
        return y


class CPU:
    @staticmethod
    def linear(x,w,b):
        return (x.reshape(-1,x.shape[-1])@w.T+b).reshape(*x.shape[:-1],len(w))

    norm = staticmethod(normalize)
    renewal = staticmethod(renewal)

    @staticmethod
    def join(a,b,scale):
        return a/(1+np.exp(-b)) if scale==0 else a+np.float32(scale)*b


def panel_input(outcomes):
    event = np.asarray(outcomes,dtype='<f4')
    require(event.shape==(8,16) and np.isin(event,[0,1]).all(),'public prefix')
    r,t = np.indices((8,16))
    obs = np.stack([event*2-1,((r+t)%3)-1,((t%2)*2)-1,np.where(t%5,0.,1.)],axis=-1)
    cost = ((t[...,None]*3+r[...,None]+np.arange(4)*7)%17)/16.
    legal = ((t[...,None]+r[...,None]+np.arange(4))%3!=0)
    legal[:,::7] = False
    x = encode(np.concatenate([obs,np.abs(obs),cost,legal],axis=-1).astype('<f4'))
    return x,legal


def prepare(size,pins,c):
    d,n = SIZES[size]
    factors = np.frombuffer(zlib.decompress(base64.b64decode(pins['factor'])),dtype='<f4').reshape(4,d)
    require(dig(factors)==pins['factor_digest'],'factors')
    params,before,after = {},{},{}
    for k,w,b in emit(size,c):
        before[k+'.weight'],before[k+'.bias'] = dig(w),dig(b)
        if k.endswith('.drive'):
            original = w if k=='blocks.0.drive' else w.copy()
            install(original,factors)
            after[k+'.weight'] = dig(original)
        params[k]=(w,b)
    counts = sum(w.size+b.size for w,b in params.values())
    facts = dict(base=aggregate(before),drives=aggregate(after),parameters=counts,
                 tensors=len(before),layers=len(after),first=after['blocks.0.drive.weight'])
    if facts!=pins['facts']:
        print('failed identity',size,json.dumps(facts),flush=True)
        raise ValueError('CPU model identity')
    return params,facts


def forward(size,params,backend,x,c):
    d,n = SIZES[size]
    used = set()
    def affine(x,name):
        used.add(name)
        return backend.linear(x,*params[name])
    h = affine(x,'input_projection')
    state = []
    for j in range(n):
        prefix = 'blocks.'+str(j)+'.'
        z = backend.norm(h)
        value,s = backend.renewal(affine(z,prefix+'drive'),affine(z,prefix+'time'))
        require(((s>=0)&(s<=1)).all(),'finite states')
        state.append(s)
        gate = affine(z,prefix+'gate')
        hidden = backend.join(value,gate,0.)
        h = backend.join(h,affine(hidden,prefix+'out'),n**-.5)
    results = {name:affine(h,'heads.'+name) for name in HEADS}
    require(used==set(params),'inactive tensors')
    query = np.zeros((733,1,32),dtype='<f4')
    query[:,:,4:8] = 1
    addr = (np.sqrt(12*d)/8*c[:,40:773].T[:,None,:]).astype('<f4',order='C')
    h0 = backend.join(affine(query,'input_projection'),addr,1.)
    q = backend.norm(h0)
    value,_ = backend.renewal(affine(q,'blocks.0.drive'),affine(q,'blocks.0.time'))
    rows = np.arange(d)
    probe = np.eye(4)[:,(rows//2)%4]*(1-2*(rows%2))*np.where(rows%16<8,.9,.1)
    readout = np.ascontiguousarray(probe/(2*CONTRAST*(d//16)),dtype='<f4')
    codes = backend.linear(value,readout,np.zeros(4,'<f4'))[:,0]
    return dict(**results,h=h,state=np.stack(state),codes=codes)


def compare(a,b,legal):
    errors = {}
    for k in a:
        require(a[k].shape==b[k].shape and np.isfinite(a[k]).all() and np.isfinite(b[k]).all(),'finite')
        gap = abs(a[k].astype(float)-b[k].astype(float))
        errors[k]=dict(peak=float(gap.max()),mean=float(gap.mean()),n=gap.size)
    cpu,gpu = proposals(a,legal),proposals(b,legal)
    delta = np.argwhere(cpu!=gpu)
    ranked = np.where(legal&(a['VERIFY']>0),a['ACT'],-np.inf)
    ranked = np.sort(np.concatenate([ranked,np.zeros((*legal.shape[:2],1))],axis=2),axis=2)
    gaps = ranked[:,:,-1]-ranked[:,:,-2]
    changes = [[int(i),int(j),int(cpu[i,j]),int(gpu[i,j]),float(gaps[i,j]) if np.isfinite(gaps[i,j])
                else None] for i,j in delta]
    lex = [np.argmin(abs(z['codes'][...,None]-levels()),axis=-1).astype('u1') for z in [a,b]]
    lexical = int((lex[0]!=lex[1]).sum())
    passed = not changes and lexical==0 and all(v['peak']<=1.e-4 for v in errors.values())
    return dict(errors=errors,decisions=cpu.size,changes=changes,lexical_mismatches=lexical,
                cpu_lexical=dig(lex[0]),gpu_lexical=dig(lex[1]),
                cpu_actions=dig(cpu.astype('u1')),gpu_actions=dig(gpu.astype('u1')),passed=passed)


def run(pins,cu,device=True):
    size = pins['size']
    t = monotonic()
    x,legal = panel_input(pins['outcomes'])
    require(dig(x)==pins['inputs'],'input digest')
    c = basis(SIZES[size][0])
    params,facts = prepare(size,pins,c)
    elapsed = monotonic()-t
    print('verified',size,facts['parameters'],flush=True)
    t = monotonic()
    a = forward(size,params,CPU(),x,c)
    cpu_time = monotonic()-t
    if not device:
        return a,legal
    with tempfile.TemporaryDirectory(prefix='hcsn-qualification-') as tmp:
        backend = GPU(Path(tmp),cu)
        t = monotonic()
        b = forward(size,params,backend,x,c)
        gpu_time = monotonic()-t
        backend.lib.finish()
    return dict(size=size,numpy=np.__version__,facts=facts,cublas=backend.version,inputs=dig(x),
                seconds=dict(cpu_build=elapsed,cpu_forward=cpu_time,gpu_with_transfers=gpu_time),
                **compare(a,b,legal))
