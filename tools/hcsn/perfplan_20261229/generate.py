"""Generate a standalone research component. No Rust build or timing in this generator."""
import ast,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
NATIVE='e403ba629fe25421937dc0f17da43edfca5514ce62a5310a106747d986411a0e'
MEMORY='4cca6ba216672675d5552d54516c288e1680e2d2ae74222b4e892086ebfc782e'
FRAMING='95af3ea198d77dfd1012d43d65159ccfedd1d4c668aec738772c4044c3d14483'
def sha(v):return hashlib.sha256(v).hexdigest()
def check(q,s):
    if not q:raise ValueError(s)
def read(p,h):
    check(p.resolve()==p and p.is_file(),'input path')
    b=p.read_bytes()
    check(sha(b)==h,'input identity')
    return b.decode()
def one(text,a,b):
    check(text.count(a)==1,'anchor')
    return text.replace(a,b)
def snippet(src,begin,end):
    start=src.index(begin)
    return src[start:src.index(end,start)]
def validation(src):
    block=snippet(src,'    let mut schema_oracle_parts = Vec::with_capacity','    let row = sqlx::query(')
    baseline=one(block,'    let schema_objects = read_required_schema_objects(&mut *connection).await?;\n','')
    # All actual database reads and content checks stay in place. Borrow for this function only.
    candidate=baseline
    for before,after in [
        ('.iter().zip(schema_objects)', '.iter().zip(&schema_objects)'),
        ('let object_type: String =','let object_type: &str ='),
        ('let sql: Option<String> =','let sql: Option<&str> ='),
        ('((*name).to_string(), object_type, sql)','(*name, object_type, sql)'),
        ('left.0.cmp(&right.0)','left.0.cmp(right.0)')]:
        candidate=one(candidate,before,after)
    def wrap(name,body):
        return 'fn '+name+'(schema_objects:Vec<SqliteRow>)->Result<(),CognitiveStoreError>{\n'+body+'    Ok(())\n}\n'
    return wrap('owned',baseline)+wrap('borrowed',candidate)
def build(native,root):
    raw=read(native,NATIVE)
    src=read(root/'codex-rs/hepta-memory/src/cognitive_store.rs',MEMORY)
    frame=read(root/'codex-rs/hepta-memory/src/framing.rs',FRAMING)
    fn=snippet(frame,'pub(crate) fn frame_part','/// Stable, platform-aware')
    constants=snippet(src,'const REQUIRED_SCHEMA_ORACLE_SHA256: &str =','#[derive(Debug, thiserror::Error)]')
    asts=ast.parse(raw)
    entries={node.targets[0].id:ast.literal_eval(node.value) for node in asts.body if isinstance(node,ast.Assign)}
    old=entries['RUST']
    check(sha(old.encode())=='b748b006811dfd0eaf8ed1fba7b3cfaefbf3e4bf568a8b6eeef5b9ec5879dbb3','base extractor')
    stem=old[:old.index('async fn run()')]
    supplement=(HERE/'matrix.rs').read_text()
    rust='\n'.join([stem,'use codex_hepta_contracts::Sha256Digest;\nuse sha2::{Digest,Sha256};',
                    fn,constants,validation(src),supplement])
    source=one(raw,'RUST='+repr(old),'RUST='+repr(rust))
    pins=entries['PINS']
    source=one(source,'PINS='+repr(pins),'PINS='+repr({**pins,'src/framing.rs':FRAMING}))
    for a,b in [
        ("'sqlx','rustix','serde_json','tokio'","'sqlx','rustix','serde_json','tokio','sha2','codex_hepta_contracts'"),
        ("len(found)==4","len(found)==6"),
        ("['queries']==512 and len(rec['result']['total_ns'])==4","['queries']==1024 and len(rec['result']['series_ns'])==4"),
        ('Compile one SQLx lookup control','Compile the four SQLx controls'),
        ("resource.setrlimit(resource.RLIMIT_CORE,(0,0))","resource.setrlimit(resource.RLIMIT_CORE,(0,0))\n    os.nice(12)")]:
        source=one(source,a,b)
    compile(source,'offline.py','exec')
    result=source.encode()
    return result,dict(script_sha256=sha(result),bytes=len(result),rust_sha256=sha(rust.encode()),
             baseline=NATIVE,guarded_sources=len(pins)+1,matrix_sha256=sha(supplement.encode()),
             source_verified=True,rust_compiled=False,component_executed=False,agentd=False,qualification=False)
if __name__=='__main__':
    blob,manifest=build(*[Path(p).absolute() for p in sys.argv[1:3]])
    with Path(sys.argv[3]).open('xb') as stream:stream.write(blob)
    print(json.dumps(manifest,sort_keys=True,indent=2))
