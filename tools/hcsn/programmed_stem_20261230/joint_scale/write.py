"""Physical F32 writer with content reuse of equal chunks. All arrays use the upstream V2 shape."""
from pathlib import Path
from dataclasses import replace,asdict
import tempfile,os,hashlib,json,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from geometry import D,E,h,C,Layout,HEADS,ETA,sources
from logic import compile_field
def expand(g,q,target):
    # B has orthonormal columns in exact arithmetic. Read and write the hidden stream in these axes.
    lift=q[:,:32];blend=q[:,32:60]
    assert np.max(abs(q.T@q-np.eye(60)))<1e-12
    yield 'input_projection.weight',lift
    yield 'input_projection.bias',np.zeros(g.W)
    src=g.drive@lift.T
    time=g.time@lift.T
    for i in range(g.L):
        key='blocks.'+str(i)+'.'
        yield key+'drive.weight',np.repeat(src,128,axis=0)
        yield key+'drive.bias',np.zeros(g.W)
        yield key+'time.weight',np.repeat(time,128,axis=0)
        yield key+'time.bias',np.full(g.W,g.tb)
        yield key+'gate.weight',np.tile(g.gate(i)@lift.T,(g.N,1))
        yield key+'gate.bias',np.full(g.W,g.gb)
        yield key+'out.weight',blend@g.encode(target[i])
        yield key+'out.bias',np.zeros(g.W)
    for i,name in enumerate(HEADS):
        yield 'heads.'+name+'.weight',blend.T[4*i:4*i+4]/ETA
        yield 'heads.'+name+'.bias',np.zeros(4)
def archive(store,folder,specs,generated,meta,width):
    assert not folder.exists()
    cap=128*width
    size=4*cap+128
    assert store._capacity(size)==cap
    with tempfile.TemporaryDirectory(dir=folder.parent) as td:
        stage=Path(td)/'new';stage.mkdir()
        saved={};index=0;size_disk=0;tensors=[];unique=0
        for spec,(key,x) in zip(specs,generated,strict=True):
            assert key==spec.name and tuple(spec.shape)==x.shape,(key,spec.name,x.shape,spec.shape)
            w=np.ascontiguousarray(x,dtype='<f4').reshape(-1)
            assert np.isfinite(w).all() and w.size==spec.numel
            payload=memoryview(w).cast('B')
            entry=dict(name=key,shape=list(spec.shape),owner=spec.owner,category=spec.category,
                      assignment=spec.assignment,dtype='<f4',numel=w.size,nonzero=int(np.count_nonzero(w)),
                      payload_sha256=h(payload),chunks=[])
            for start in range(0,len(w),cap):
                values=w[start:start+cap]
                b=store._header(len(values))+values.tobytes()
                dig=h(b)
                local=f'chunk_{index:08d}.npy'
                p=stage/local
                if dig in saved:
                    ref=stage/saved[dig]
                    assert ref.read_bytes()==b
                    os.link(ref,p)
                else:
                    with p.open('xb') as f:
                        assert f.write(b)==len(b)
                        f.flush();os.fsync(f.fileno())
                    p.chmod(0o444)
                    saved[dig]=local;size_disk+=len(b);unique+=len(values)
                entry['chunks'].append(dict(file=local,count=len(values),offset=start,file_bytes=len(b),
                                       sha256=dig,nonzero=int(np.count_nonzero(values))))
                index+=1
            tensors.append(entry)
        m=dict(schema=store.SCHEMA,format='npy-v1-f32le',max_chunk_bytes=size,metadata=meta,
               tensors=tensors,counts=store._counts(tensors))
        b=store._json_bytes(store.validate_manifest(m))
        (stage/'manifest.json').write_bytes(b)
        assert store.verify_checkpoint(stage)==m
        assert not folder.exists()
        stage.rename(folder)
    return dict(manifest=h(b),tensors=len(specs),metadata=meta,counts=m['counts'],
           distinct_chunks=len(saved),unique_chunk_bytes=size_disk,unique_chunk_scalars=unique)
def write(prog,store,key,work):
    g=Layout(key);p=prog.DirectProgram(g.size)
    assert tuple(prog.FAMILIES)==HEADS and (p.config.width,p.config.layers)==(g.W,g.L)
    t,info=compile_field(g,work)
    assert info==json.loads((D/'FIELDS.json').read_bytes())[key]
    q=p.basis[:,:60].copy()
    meta=dict(schema='hepta.typed.parameter.field.dct.v1',compiler=p.compiler_hash,
              version=h(Path(__file__).read_bytes()),geometry=h((D/'geometry.py').read_bytes()),
              logic=h((D/'logic.py').read_bytes()),target=info['image'],shared=info['shared'],
              authority='DENY_ALL',gpu=False,order=list(HEADS),config=asdict(p.config),basis=h(q.tobytes()))
    specs=[replace(s,assignment='typed_dense_direct_v1') for s in p.specs]
    return archive(store,work/'joint'/key,specs,expand(g,q,t),meta,g.W)
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    work=Path(sys.argv[1])
    with tempfile.TemporaryDirectory() as td:
        prog,store=sources(work/'base',Path(td))
        print(json.dumps(write(prog,store,sys.argv[2],work),sort_keys=True,indent=1))
