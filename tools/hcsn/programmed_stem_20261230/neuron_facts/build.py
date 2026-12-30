"""Offline assembly. The 97 upstream module bytes are authenticated by the existing builder."""
from contract import *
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
def compile_native(tmp):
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
    blobs,meta=compile_all()
    seal='const SEALED:[&str;9]='+json.dumps(meta['artifact_sha256'])+';\n'
    seal+='const COO:[&str;2]='+json.dumps(meta['coo_sha256'])+';\n'
    seal+='const ART:[&[u8];9]=['
    for i,v in enumerate(blobs):
        (src/str(i)).write_bytes(v)
        seal+=f'include_bytes!("{i}"),'
    (src/'seal.rs').write_text(seal+'];\n')
    for f,dest in [('facts.rs','main.rs'),('role.rs','role.rs')]:
        (src/dest).write_bytes((HERE/f).read_bytes())
    b.cargo(tree,'build','--locked','--quiet')
    return tree/'target/debug/neuron-consumer'
def run(tmp):
    exe=compile_native(tmp)
    packet=inputs()
    with tempfile.TemporaryDirectory(dir=tmp,prefix='evidence-') as scratch:
        for invalid in (packet[:-1],packet+b'\0',b'\0'*8):
            result=subprocess.run([exe],input=invalid,cwd=scratch,capture_output=True)
            need(result.returncode!=0 and b'assertion failed' in result.stderr and not list(Path(scratch).iterdir()))
        raw=subprocess.check_output([exe],input=packet,cwd=scratch)
        obj=json.loads(raw)
        need(obj['input_sha256']==sha(packet))
        obj['invalid_packet_denials']=3
        return obj
