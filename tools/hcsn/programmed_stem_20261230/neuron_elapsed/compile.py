"""Create an isolated build of the previous unmodified loader and Rust source graph."""
import sys,importlib.util,shutil,subprocess,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent/'neuron_consumer'
PIN='e206030a2e0e3b8f600d0414bc25c7e0e13348da30721350beaf331d47aa9c54'
SOURCE='fbbb4f78aaf3d47b3b71079a5c19d5e39cae4add1dcfdff91762f1b0427aaca7'


def need(ok):
    if not ok:
        raise RuntimeError('elapsed invariant')


def digest(x):
    return hashlib.sha256(x).hexdigest()


def prior():
    raw=(BASE/'LOCK.json').read_bytes()
    need(digest(raw)==PIN and digest((BASE/'RESULTS.json').read_bytes())==SOURCE)
    for name,h in json.loads(raw)['files'].items():
        need(digest((BASE/name).read_bytes())==h)
    return json.loads((BASE/'RESULTS.json').read_bytes())['run']


def factory(here):
    need(here.parent==ROOT and here.resolve()==here)
    prior()
    for name in ('build.py','SOURCE.json','Cargo.lock'):
        (here/name).write_bytes((BASE/name).read_bytes())
    spec=importlib.util.spec_from_file_location('verified_builder',here/'build.py')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def init(here,source):
    build=factory(here)
    tree=here/'compiled'
    tree.mkdir()
    build.prepare(tree,source)
    return build


def drive(here,elapsed):
    build=factory(here)
    tree=here/'compiled'
    need((tree/'Cargo.lock').read_bytes()==(BASE/'Cargo.lock').read_bytes())
    for p,n,h in build.entries():
        raw=(tree/p).read_bytes()
        need(len(raw)==n and hashlib.sha1(b'blob %d\0'%n+raw).hexdigest()==h)
    src=tree/'src'
    (src/'consumer').mkdir(exist_ok=True)
    (src/'consumer/adapter.rs').write_bytes((BASE/'adapter.rs').read_bytes())
    (src/'consumer.rs').write_bytes((BASE/'driver.rs').read_bytes()+b'\ninclude!("elapsed.rs");\n')
    (src/'main.rs').write_text('#![forbid(unsafe_code)]\n#[allow(dead_code)] mod consumer;\nfn main(){consumer::clock_test();}\n')
    (src/'elapsed.rs').write_bytes(elapsed)
    build.cargo(tree,'build','--locked','--quiet')
    with build.TemporaryDirectory(dir=here) as trial:
        return json.loads(subprocess.check_output([tree/'target/debug/neuron-consumer'],cwd=trial))
