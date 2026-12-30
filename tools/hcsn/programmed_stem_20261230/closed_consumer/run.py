"""HCF1 runner. Three independent processes, no row-level output or model text."""
from contextlib import contextmanager
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

if __package__:
    from .verify import expected, decode, CLASSES, LIMIT, validate
else:
    from verify import expected, decode, CLASSES, LIMIT, validate

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from hia_feedback.native import Native, Q, S


def table():
    fn = Native()
    lut = bytearray()
    for proposal in range(8):
        for winner in range(8):
            mask = 0
            for slot in range(1, 8):
                product = fn.mass(Q*int(proposal==slot), Q*int(winner==slot), 1, 0)
                if fn.gate(product, S//2):
                    mask |= 1<<slot
            lut.append(mask or 1)
            validate(lut[-1] == (1<<proposal if proposal==winner else 1))
    return bytes(lut), fn.calls


def stage(work, root):
    spec = importlib.util.spec_from_file_location('pinned_bridge', HERE.parent/'organ_bridge'/'bridge.py')
    bridge = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bridge)
    def put(name, data):
        path = work/name
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_bytes(data.encode('utf8') if type(data) is str else data)
    def manifest(name,deps):
        return '[package]\nname="'+name+'"\nversion="0.1.0"\nedition="2021"\n[dependencies]\n'+deps
    put('types/Cargo.toml', manifest('codex-hepta-types','sha2="=0.10.9"\n'))
    put('neuron/Cargo.toml', manifest('codex-hepta-neuron','codex-hepta-types={path="../types"}\n'))
    put('Cargo.toml', manifest('closed-consumer',
        'codex-hepta-types={path="types"}\ncodex-hepta-neuron={path="neuron"}\n'))
    pins = {k:v for k,v in bridge.PINS.items() if '/' in k}
    validate(len(pins)==7)
    for key,pin in pins.items():
        crate,src = key.split('/')
        data = (Path(root)/'codex-rs'/('hepta-'+crate)/'src'/src).read_bytes()
        validate(sha256(data).hexdigest()==pin)
        if src=='runtime_types.rs':
            runtime = data.decode()
        else:
            put(crate+'/src/'+src,data)
    mods = ('bounded','identity','digest','canonical_digest','cell_role')
    put('types/src/lib.rs',''.join('pub mod '+m+'; pub use '+m+'::*;\n' for m in mods))
    parts = []
    for marker in ('pub fn canonical_feature_vector_digest_v1(', 'fn digest_q24_vector('):
        start = runtime.index(marker)
        parts.append(runtime[start:runtime.index('\n}',start)+2])
    put('neuron/src/lib.rs','use codex_hepta_types::{Digest32,Generation};\n'
        'pub struct NeuronRuntimeConfigV1 {pub encoder_digest:Digest32,pub generation:Generation}\n'
        'mod shared_encoder; pub use shared_encoder::*;\n'+'\n'.join(parts)+'\n')
    for name in ('main.rs','cells.rs'):
        raw = (HERE/name).read_bytes()
        put('src/'+name, raw)
        pins[name]=sha256(raw).hexdigest()
    old = tempfile.tempdir
    try:
        tempfile.tempdir = str(work)
        lut,calls = table()
    finally:
        tempfile.tempdir = old
    put('src/routes.bin',lut)
    pins['routes.bin'] = sha256(lut).hexdigest()
    return lut, dict(pins=pins, hia_calls_per_build=calls)


@contextmanager
def build(root):
    with tempfile.TemporaryDirectory(prefix='.run-',dir=HERE) as tmp:
        work=Path(tmp)
        lut,meta=stage(work,root)
        env=dict(os.environ, CARGO_NET_OFFLINE='true', CARGO_TARGET_DIR=str(work/'target'),
                 TMPDIR=tmp, RUSTUP_NO_UPDATE_CHECK='1')
        def launch(*args, data=b''):
            return subprocess.run(args,cwd=work,env=env,check=True,input=data,
                stdout=subprocess.PIPE,timeout=160).stdout
        meta['rustc']=launch('rustc','--version').decode().strip()
        launch('cargo','build','--offline','--release','--quiet')
        meta['cargo_lock_sha256']=sha256((work/'Cargo.lock').read_bytes()).hexdigest()
        executable=str(work/'target/release/closed-consumer')
        def call(data,*args):
            return launch(executable,*args,data=data)
        yield call,lut,meta


def consume(context, packet, split=None):
    validate(type(packet) is bytes and 112<len(packet)<=LIMIT)
    call,lut,meta=context
    n=int.from_bytes(packet[4:8],'big')
    if split is None:
        split=n//2
    validate(type(split) is int and 0<=split<=n<=100000)
    # Independently attest the expected prefix before accepting it for recovery.
    final,provisional=expected(packet,split,lut)
    direct=call(packet)
    validate(direct==final+n.to_bytes(4,'big'))
    partial=call(packet[:80+40*split],'pause',str(split))
    validate(partial==provisional and len(partial)==492)
    anchor=sha256(partial).digest()
    resumed=call(anchor+partial+packet,'resume')
    validate(resumed==final+(n-split).to_bytes(4,'big'))
    return dict(schema='hepta.closed-consumer.v1',authority='DENY_ALL',executed=False,
                external_actions=0, routes=CLASSES, wire_sha256=sha256(packet).hexdigest(),
                index_sha256=sha256(final).hexdigest(), **decode(final), **meta,
                checkpoint_bytes=len(partial),checkpoint_sha256=anchor.hex(),
                split=split, full_forwards=n, suffix_forwards=n-split, typed_receipts=5*n,
                independent_match=True, resumed_match=True)


def run(root,packet,split=None):
    with build(root) as context:
        return consume(context,packet,split)


if __name__=='__main__':
    if len(sys.argv) not in (2,3):
        raise SystemExit('run.py REPOSITORY [split] < file.hcf')
    packet=sys.stdin.buffer.read(LIMIT+1)
    result=run(sys.argv[1],packet,int(sys.argv[2]) if len(sys.argv)>2 else None)
    print(json.dumps(result,indent=2,sort_keys=True))
