"""Compile the 97 byte-checked Rust modules and the independent host adapter."""
from pathlib import Path
import argparse,hashlib,importlib.util,json,subprocess,sys,tempfile
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent/'neuron_consumer'
TASK=ROOT.parent/'neuron_task'
sys.path.insert(0,str(ROOT.parent))
from neuron_task import compile as C,events as E


def prepare(here,source):
    for name in ('build.py','SOURCE.json','Cargo.lock'):
        (here/name).write_bytes((BASE/name).read_bytes())
    b=builder(here)
    (here/'compiled').mkdir()
    b.prepare(here/'compiled',source)


def builder(here):
    C.prior()
    C.need(here.resolve()==here and here.parent==ROOT)
    for name in ('build.py','SOURCE.json','Cargo.lock'):
        C.need((here/name).read_bytes()==(BASE/name).read_bytes())
    spec=importlib.util.spec_from_file_location('rust_build',here/'build.py')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(here):
    b=builder(here)
    tree=here/'compiled'
    for name,n,key in b.entries():
        raw=(tree/name).read_bytes()
        C.need(len(raw)==n and b.sha1(b'blob %d\0'%n+raw).hexdigest()==key)
    manifest=b.CARGO.replace('[dependencies]\n','[dependencies]\ncodex-hepta-infer-core = { path = "hepta-infer-core" }\n')
    (tree/'Cargo.toml').write_text(manifest)
    before='name = "neuron-consumer"\nversion = "0.0.1"\ndependencies = [\n'
    lock=(BASE/'Cargo.lock').read_text()
    C.need(lock.count(before)==1)
    (tree/'Cargo.lock').write_text(lock.replace(before,before+' "codex-hepta-infer-core",\n'))
    src=tree/'src'
    (src/'consumer').mkdir(exist_ok=True)
    (src/'consumer/adapter.rs').write_bytes((BASE/'adapter.rs').read_bytes()+b'\ninclude!("bind.rs");\n')
    (src/'consumer/bind.rs').write_bytes((ROOT/'bind.rs').read_bytes())
    (src/'consumer.rs').write_bytes((BASE/'driver.rs').read_bytes()+b'\ninclude!("task.rs");\ninclude!("role.rs");\ninclude!("trace.rs");\n')
    (src/'main.rs').write_text('#![forbid(unsafe_code)]\n#[allow(dead_code)] mod consumer;\nfn main(){consumer::run();}\n')
    (src/'task.rs').write_bytes((TASK/'task.rs').read_bytes())
    for name in ('role.rs','trace.rs'):
        (src/name).write_bytes((ROOT/name).read_bytes())
    b.cargo(tree,'build','--locked','--quiet')
    frames=E.packets()[0]
    with tempfile.TemporaryDirectory(dir=here) as trial:
        result=subprocess.check_output([tree/'target/debug/neuron-consumer'],cwd=trial,input=frames,timeout=900)
    return json.loads(result)


if __name__=='__main__':
    from check import check
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--source',type=Path)
    mode.add_argument('--fetch',action='store_true')
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(dir=ROOT) as work:
        here=Path(work)
        prepare(here,args.source)
        check(run(here))
