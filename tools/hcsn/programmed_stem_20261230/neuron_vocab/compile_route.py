"""Offline assembly. The 97 upstream module bytes are authenticated by the existing builder."""
from bridge import *
import importlib.util, subprocess, tempfile, os, shutil
def prepare(tmp,source=None):
    need(tmp.parent==HERE and tmp.resolve()==tmp)
    for f in ('build.py','SOURCE.json','Cargo.lock'):
        (tmp/f).write_bytes((BASE/f).read_bytes())
    builder=load(tmp)
    if source is None:
        source=tmp/'src'
        for name,n,blob in builder.entries():
            raw=(BASE/'memory_probe'/name).read_bytes()
            dest=source/'codex-rs'/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(raw)
    (tmp/'compiled').mkdir()
    builder.prepare(tmp/'compiled',source)
def load(tmp):
    need(tmp.parent==HERE and tmp.resolve()==tmp)
    for f in ('build.py','SOURCE.json','Cargo.lock'):
        need((tmp/f).read_bytes()==(BASE/f).read_bytes())
    spec=importlib.util.spec_from_file_location('nf_builder',tmp/'build.py')
    b=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b)
    return b
def emit(tmp,t,age):
    b=load(tmp)
    tree=tmp/'compiled'
    for name,n,key in b.entries():
        raw=(tree/name).read_bytes()
        need(len(raw)==n and b.sha1(b'blob %d\0'%n+raw).hexdigest()==key)
    manifest=b.CARGO.replace('[dependencies]\n','[dependencies]\ncodex-hepta-infer-core = { path = "hepta-infer-core" }\n')
    (tree/'Cargo.toml').write_text(manifest)
    before='name = "neuron-consumer"\nversion = "0.0.1"\ndependencies = [\n'
    lock=(BASE/'Cargo.lock').read_text()
    need(lock.count(before)==1)
    (tree/'Cargo.lock').write_text(lock.replace(before,before+' "codex-hepta-infer-core",\n'))
    src=tree/'src'
    blobs=[shard(t,k) for k in range(30)]+[limb()]
    coo=sha(C.snapshot(t))
    seal='const SEALED:[&str;31]='+json.dumps(list(map(sha,blobs)))+';\n'
    seal+='const RELATIONS:[u16;41]='+json.dumps(REL)+';\n'
    seal+=f'const EPOCH:u64={age};\nconst SOURCE:&str="{coo}";\n'
    seal+='const ART:[&[u8];31]=['
    for i,v in enumerate(blobs):
        (src/str(i)).write_bytes(v)
        seal+=f'include_bytes!("{i}"),'
    (src/'seal.rs').write_text(seal+'];\n')
    for f,dest in [('vocab.rs','main.rs'),('role.rs','role.rs')]:
        (src/dest).write_bytes((HERE/f).read_bytes())
    b.cargo(tree,'build','--locked','--quiet')
    exe=tree/'target/debug/neuron-consumer'
    return exe,{'sha':coo,'sizes':list(map(len,blobs)),'hashes':list(map(sha,blobs)),
                'widths':[int.from_bytes(x[12:14],'little') for x in blobs[:30]]}
def shard(t,g):
    rows=[(a+(r<<12),4096|v[0] if len(v)==1 else 8192)
          for (a,r),v in sorted(t.items()) if (a-1)//128==g]
    d,o,h=23,14,len(rows)
    w=[1024*C.sign(k,i) for i in range(d) for k,_ in rows]+[-1024*(d+2)]*h
    out=[4*((v>>i)&1) for _,v in rows for i in range(o)]
    return C.artifact(d,h,o,w+out+[sum(out[i::o])-1 for i in range(o)])
def limb():
    d,h,o=5,16,17
    w=[2048*C.sign(k,i) for i in range(d) for k in range(h)]+[-2048*d]*h
    w.extend(8192*int(i==j) for i in range(h) for j in range(o))
    return C.artifact(d,h,o,w+[4096]*16+[-4096])
from struct import pack as wire,iter_unpack
def run(tmp,exe,coords,physical):
    need(len(physical)%24==0)
    payload=wire('<4sII',b'NVP1',len(coords),len(physical)//24)
    payload+=b''.join(wire('<6H',*q) for q in coords+physical)
    with tempfile.TemporaryDirectory(dir=tmp,prefix='journals-') as sandbox:
        out=subprocess.check_output([exe],cwd=sandbox,input=payload)
        need(not list(Path(sandbox).iterdir()))
    raw,rest=out[:18*len(coords)],out[18*len(coords):]
    receipt=json.loads(rest)
    need(receipt['numeric']==sha(raw) and receipt['input']==sha(payload))
    need(receipt['authority']=='DENY_ALL' and receipt['external_actions']==0)
    need(receipt['queries']==len(coords) and len(receipt['formal'])*24==len(physical))
    stream=[list(v) for v in iter_unpack('<BH5HBI',raw)]
    need(len(stream)==len(coords))
    return stream,receipt
