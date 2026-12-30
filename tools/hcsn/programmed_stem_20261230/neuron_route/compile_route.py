"""Assemble one generation with the unchanged role and the original 97 Rust source files."""
from bridge import *
import build as existing
import tempfile,subprocess
from struct import pack as wire,iter_unpack
def initialize(folder,source):
    existing.HERE=folder
    tmp=folder/'offline'
    tmp.mkdir()
    existing.prepare(tmp,source)
    return tmp
def one_bank(age):
    src=(NF/'facts.rs').read_text()
    src=src[:src.index('struct Undo')] + src[src.index('impl Bank {'):src.index('    fn child(&self)')] + src[src.index('    fn follow(&self'):src.index('fn main()')]
    for old,new in [('age: 1,',f'age: {age},'),('const SNAP: usize = 4;',''),
                    ('qs: &[Query]) -> Value','qs: &[Query], batch: u32) -> Value'),
                    ('for e in &events {','stream.extend_from_slice(&batch.to_le_bytes());\n    for e in &events {')]:
        need(src.count(old)==1)
        src=src.replace(old,new)
    return src+(HERE/'route.rs').read_text()
def emit(tmp,t,age):
    need(age in (1,2,3))
    blobs=[C.shard(t,k) for k in range(7)]+[b'',C.limb()]  # unused legacy slot 7 has no bytes
    coo=sha(C.snapshot(t))
    idx={'artifact_sha256':list(map(sha,blobs)),'coo_sha256':[coo,coo]}
    folder=tmp.parent
    existing.HERE=folder
    (folder/'facts.rs').write_text(one_bank(age))
    (folder/'role.rs').write_bytes((NF/'role.rs').read_bytes())
    # Only bind an isolated in-memory builder instance and private copies of the research shims.
    existing.compile_all=lambda:(blobs,idx)
    exe=existing.compile_native(tmp)
    return exe,{'sha':coo,'sizes':list(map(len,blobs)),'hashes':list(map(sha,blobs)),
              'widths':[int.from_bytes(x[12:14],'little') for x in blobs[:7]],
              'shim':sha((folder/'facts.rs').read_bytes())}
def run(tmp,exe,coords,physical):
    need(len(physical)%24==0)
    payload=wire('<4sII',b'NRP1',len(coords),len(physical)//24)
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
