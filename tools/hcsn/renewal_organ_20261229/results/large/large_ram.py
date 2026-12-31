"""Materialize every F32 tensor in memory. Match the original NPY manifest before editing."""
import hashlib,numpy as np,gc
from hcsn.direct_stem_20261227.program import DirectProgram
from hcsn.foundation_20261227 import artifacts as af
from clock_draw import save,sha
from large_build import EXPECTED
def check(condition,message):
    if not condition:raise ValueError(message)
def raw(a):return memoryview(np.ascontiguousarray(a)).cast('B')
def digest(a):return sha(raw(a))
def materialize(size):
    p=DirectProgram(size)
    check(p.compiler_hash=='5de6d87a9d38700edb65766c1f2129bbd8a47b405b276b5b78191dea9f67f081','compiler')
    width=8<<20;capacity=af._capacity(width)
    data={};tensors=[];index=0
    for spec in p.specs:
        a=np.empty(spec.numel,dtype='<f4')
        chunks=[]
        for lo in range(0,spec.numel,capacity):
            n=min(spec.numel-lo,capacity)
            b=p.fill(spec,lo,n)
            check(b.dtype==a.dtype and b.shape==(n,)and np.isfinite(b).all(),'assignment')
            a[lo:lo+n]=b
            header=af._header(n);h=hashlib.sha256(header);h.update(raw(a[lo:lo+n]))
            chunks.append(dict(file='chunk_%08d.npy'%index,offset=lo,count=n,file_bytes=len(header)+4*n,
                               sha256=h.hexdigest(),nonzero=int(np.count_nonzero(b))))
            index+=1
        data[spec.name]=a.reshape(spec.shape)
        tensors.append(dict(name=spec.name,shape=list(spec.shape),owner=spec.owner,
           category=spec.category,assignment=spec.assignment,dtype='<f4',numel=spec.numel,
           nonzero=sum(c['nonzero']for c in chunks),payload_sha256=digest(a),chunks=chunks))
    m=dict(schema=af.SCHEMA,format='npy-v1-f32le',max_chunk_bytes=width,
           metadata=p.metadata(),tensors=tensors,counts=af._counts(tensors))
    h=sha(af._json_bytes(af.validate_manifest(m)))
    print('in_memory',size,h,len(data),index,flush=True)
    check([h,sum(v.size for v in data.values())]==EXPECTED[size],'base identity')
    return p,data,dict(manifest=h,counts=m['counts'],tensors=len(data))
def test(d):
    z={}
    for size in EXPECTED:
        p,w,info=materialize(size)
        info['distinct_arrays']=len(set(int(a.ctypes.data)for a in w.values()))
        info['memory_bytes']=sum(a.nbytes for a in w.values())
        check(info['distinct_arrays']==len(w),'aliases')
        z[size]=info
        del w,p
        gc.collect()
    save(d,'ram.json',z)
