"""Deterministic image analysis and synthesis. No image file needed to write weights."""
import argparse
from hashlib import sha256
import gzip
import json
from pathlib import Path
import resource
import struct
from time import perf_counter
import numpy as np
from ..renewal_evidence_20261228.runtime import Reader, linear

DOC=Path(__file__).resolve().parents[3]/'research/hcsn_fashion_direct_20261229'
PINS={'0.1B':'bb307e26b71aea479d9a191ad026d41e551d2d4a878eb94d1ebcfff2562636ae',
      '0.5B':'d28185f4e1324b7e029e47f9ee3a74fb46e6d79cef5dcabaf76d126deca7d527',
      '1B':'e80302402571870144f07a384b2a02f950200b323f6460ea71a036df788505f9'}
def check(x,m):
    if not x: raise ValueError(m)

def digest(data):
    return sha256(data).hexdigest()

def basis(n):
    check(n in (41,128),'budget')
    i=np.arange(28)
    a=np.cos(np.pi/28*i[:,None]*(i+.5))/np.sqrt(14.)
    a[0]/=np.sqrt(2.)
    pairs=sorted((u+v,u,v) for u in range(28) for v in range(28))[:n]
    f=np.stack([np.outer(a[u],a[v]).ravel() for _,u,v in pairs])
    check(abs(f@f.T-np.eye(n)).max()<5e-14,'orthogonality')
    return f.astype('<f4')

def dual(w,b):
    width=w.shape[0]
    check(w.shape==(width,32) and not b.any(),'projection')
    r=np.ascontiguousarray((64./width)*w[:,:16].T,dtype='<f4')
    check(abs(r.astype('f8')@w-np.eye(16,32)).max()<1e-7,'dual')
    return r

def install(out,name,matrix):
    f=out/(name+'.f32')
    raw=matrix.tobytes()
    if not f.exists():
        with f.open('xb') as stream: stream.write(raw)
    check(f.read_bytes()==raw,'weight drift')
    return (np.fromfile(f,dtype='<f4').reshape(matrix.shape),
            dict(file=f.name,sha256=digest(raw),bytes=len(raw),shape=list(matrix.shape)))

def rows():
    return sorted(range(10000),key=lambda i:(sha256(
        f'hepta-fashion-subset-v1:2951:official_test:{i}'.encode()).digest(),i))[:512]

def pixels(f):
    meta=json.loads((DOC/'META.json').read_bytes())['entries'][0]
    check(f.stat().st_size==meta['size'] and digest(f.read_bytes())==meta['sha256'],'gzip')
    raw=gzip.decompress(f.read_bytes())
    check(len(raw)==7840016 and digest(raw)==meta['uncompressed'] and
          struct.unpack('>4I',raw[:16])==(2051,10000,28,28),'images')
    return np.frombuffer(raw,offset=16,dtype='u1').reshape(-1,784)[rows()].astype('f8')/255.

def encode(x,F):
    z=(x@F.astype('f8').T/28).astype('<f4')
    check(np.all(abs(z)<=1),'bound')
    q=np.pad(z,((0,0),(0,(-F.shape[0])%16))).reshape(len(x),-1,16)
    return z,np.concatenate([q,np.sqrt(1-q*q)],axis=-1)

def read(h,r,n):
    return np.ascontiguousarray((h@r.T).reshape(len(h),-1)[:,:n],dtype='<f4')

def score(x,z,F):
    y=(z.astype('f8')*28)@F.astype('f8')
    check(np.isfinite(y).all(),'output')
    return ((y-x)**2).mean(1),((np.clip(y,0,1)-x)**2).mean(1)

def paired(x,y):
    d=x-y
    r=1.96*d.std(ddof=1)/np.sqrt(len(d))
    return dict(delta=d.mean(),lo=d.mean()-r,hi=d.mean()+r,
                w=int((d<0).sum()),t=int((d==0).sum()),l=int((d>0).sum()))

def panel(size,p,n,x,z,d,F,out):
    d={**d,'wrong':np.roll(d['carry'],1,axis=0)}
    loss={k:score(x,v,F) for k,v in d.items()}
    metrics={k:dict(raw=a.mean(),clipped=b.mean(),code_linf=float(abs(d[k]-z).max()),
                    code_sha=digest(d[k].tobytes())) for k,(a,b) in loss.items()}
    vs={k:paired(loss['carry'][1],loss[k][1]) for k in loss if k!='carry'}
    indices=rows()[256*p:256*(p+1)]
    filename=f'loss-{size}-{n}-{p}.csv'
    # Round-trip per-image binary64 means in decimal.
    cols=[v for pair in loss.values() for v in pair]
    np.savetxt(out/filename,np.column_stack([indices,*cols]),delimiter=',',
        fmt=['%d']+['%.17g']*len(cols),comments='',
        header='index,'+','.join(k+'_'+mode for k in loss for mode in ('raw','clipped')))
    return dict(metrics=metrics,carry_against=vs,loss=filename,
                sha256=digest((out/filename).read_bytes()),
                support=all(vs[k]['hi']<0 for k in ['plain','bypass']))

def run(models,image,out,weights,size):
    started=perf_counter()
    out.mkdir(parents=True,exist_ok=True)
    weights.mkdir(parents=True,exist_ok=True)
    model=Reader(models/size)
    check(model.identity==PINS[size] and model.size==size,'parent')
    w,b=model.pair('input_projection')
    width,layers=model.cfg.width,model.cfg.layers
    r,header=install(weights,'dual-'+size,dual(w,b))
    frames={n:install(weights,'basis-'+str(n),basis(n)) for n in (41,128)}
    x=pixels(image)
    result=dict(size=size,manifest=model.identity,width=width,layers=layers,
                counts=model.manifest['counts'],readout=header,numpy=np.__version__,budgets={})
    for n,(F,info) in frames.items():
        z,events=encode(x,F)
        d={'plain':z,'bypass':read(linear(events,w,b),r,n)}
        times={}
        heads={}
        for name in ['carry','reset']:
            before=perf_counter()
            h,s,end=model.forward(events,reset=(name=='reset'))
            d[name]=read(h,r,n)
            times[name]=perf_counter()-before
            check(model.used==set(model.tensors) and len(end)==layers,'coverage')
            heads[name]=digest(b''.join(v.tobytes() for k,v in sorted(s.items())))
            del h,s,end
            print(size,n,name,times[name],flush=True)
        count=events.shape[1]
        costs=dict(plain=2*784*n,bypass=2*784*n+count*(32+16)*width,
                   full=2*784*n+count*((32+16+28)*width+layers*4*width*width))
        panels=[]
        for p in range(2):
            idx=slice(256*p,256*(p+1))
            panels.append(panel(size,p,n,x[idx],z[idx],{k:v[idx] for k,v in d.items()},F,out))
        result['budgets'][str(n)]=dict(basis=info,events=count,tensors=len(model.used),
                 matrix_mac_per_image=costs,seconds=times,panel=panels,heads_sha256=heads,
                 support=all(i['support'] for i in panels))
    model.close()
    result.update(wall=perf_counter()-started,rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (out/('result-'+size+'.json')).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ['models','image','out','weights']:parser.add_argument(name,type=Path)
    parser.add_argument('size',choices=PINS)
    run(**vars(parser.parse_args()))
