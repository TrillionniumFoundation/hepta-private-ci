"""Assemble the pinned source tree. Only copied research shims are specialized."""
from pathlib import Path
import importlib.util,json,hashlib
import guard as G
E=G.E
from calendar_form.contract import require
ROOT=G.ROOT
OLD=E.OLD
B=E.prior.B
BASE=B.BASE


def builder(here):
    B.C.prior()
    require(here.parent==ROOT and here.resolve()==here)
    for name in ('build.py','Cargo.lock','SOURCE.json'):
        require((here/name).read_bytes()==(BASE/name).read_bytes())
    spec=importlib.util.spec_from_file_location('research_builder',here/'build.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prepare(here,source):
    require(here.parent==ROOT and here.resolve()==here)
    for name in ('build.py','Cargo.lock','SOURCE.json'):
        (here/name).write_bytes((BASE/name).read_bytes())
    (here/'compiled').mkdir()
    builder(here).prepare(here/'compiled',source)


def compile_native(here):
    b=builder(here)
    tree=here/'compiled'
    for name,n,key in b.entries():
        raw=(tree/name).read_bytes()
        require(len(raw)==n and b.sha1(b'blob %d\0'%n+raw).hexdigest()==key)
    manifest=b.CARGO.replace('[dependencies]\n','[dependencies]\ncodex-hepta-infer-core = { path = "hepta-infer-core" }\n')
    (tree/'Cargo.toml').write_text(manifest)
    before='name = "neuron-consumer"\nversion = "0.0.1"\ndependencies = [\n'
    lock=(BASE/'Cargo.lock').read_text()
    require(lock.count(before)==1)
    (tree/'Cargo.lock').write_text(lock.replace(before,before+' "codex-hepta-infer-core",\n'))
    src=tree/'src'
    (src/'consumer').mkdir(exist_ok=True)
    (src/'consumer/adapter.rs').write_bytes((BASE/'adapter.rs').read_bytes()+b'\ninclude!("bind.rs");\n')
    (src/'consumer/bind.rs').write_bytes((B.ROOT/'bind.rs').read_bytes())
    includes=('task','role','trace','sense','guard')
    (src/'consumer.rs').write_bytes((BASE/'driver.rs').read_bytes()+
        ''.join(f'\ninclude!("{k}.rs");\n' for k in includes).encode())
    (src/'main.rs').write_text('#![forbid(unsafe_code)]\n#[allow(dead_code)] mod consumer;\nfn main(){consumer::from_pixels();}\n')
    (src/'task.rs').write_bytes((B.TASK/'task.rs').read_bytes())
    for name in ('role.rs','trace.rs'):
        (src/name).write_bytes((B.ROOT/name).read_bytes())
    # Preserve old role procedure and generate a second function for the new port type.
    role=(src/'role.rs').read_text()
    body=role[role.index('fn commit_one('):]
    key="head: &mut Local<'_>"
    require(body.count(key)==1 and body.count('fn commit_one(')==1)
    body=body.replace('fn commit_one(','fn submit_pixels(').replace(key,"head: &mut PixelPort<'_>")
    body=body.replace('tick: &NeuronRuntimeOutputV1,','tick: &NeuronRuntimeOutputV1, late: bool,')
    body=body.replace('let mut damaged = input.clone();','''let mut timed=input.clone();
        timed.deadline_micros=timed.monotonic_micros+2;
        for instant in [timed.deadline_micros,timed.deadline_micros+1] {
            assert!(matches!(prepare_cell_step(def,owner,&encoder,timed.clone(),instant),
                Err(CellExecutionError::DeadlineExceeded)));
        }
        let mut damaged = input.clone();''')
    body=body.replace('let proposal = decide_cell(inferred, now()).unwrap();',
        'let end=if late{input.deadline_micros}else{now()}; let proposal=decide_cell(inferred,end).unwrap();')
    body=body.replace('proposal, now()).unwrap();','proposal, if late{end}else{now()}).unwrap();')
    body=body.replace('!r.deadline_exceeded','r.deadline_exceeded==late')
    body=body.replace('input.clone(), now()).unwrap() {','input.clone(), if late{end+1}else{now()}).unwrap() {')
    require('late: bool' in body and 'r.deadline_exceeded==late' in body)
    existing=(OLD/'sensor.rs').read_text().split('fn lanes(')[0]
    require('fn sense(' in existing and 'fn read_observation(' in existing)
    (src/'sense.rs').write_text(existing[existing.index('type Observation'): ]+'\n'+body)
    (src/'guard.rs').write_bytes((ROOT/'guard.rs').read_bytes())
    bundle,details=G.weights()
    (src/'perception.bin').write_bytes(bundle)
    b.cargo(tree,'build','--locked','--quiet')
    return tree/'target/debug/neuron-consumer'
