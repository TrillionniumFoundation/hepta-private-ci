"""Prepare an offline source slice, run it on a Rust host, verify its transcript."""
import gzip
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PINS = {
    'types/bounded.rs':'5907602ef8128b3237991e737e2fc687eb5ac9c716505cc7d884eed9523ea2a9',
    'types/digest.rs':'76de22474c4c4c9838bd185c23bad28e7889fa25f918deee6468e946a883abc1',
    'types/identity.rs':'b3a20bdfa31e21380c29b3061a77c9aa552fa0d4ac8a1f7b5f51f2854d31cc9d',
    'types/canonical_digest.rs':'d3e38771d1b4c8153690d77f9d5cbac3e46b1a03e28078091b8b987c2e41a153',
    'types/cell_role.rs':'2f9378c1211a14c4f52aee8944374d27f7231ef77e4f7de35500dcc5ba594ae6',
    'neuron/shared_encoder.rs':'95695915cc1c71ae9523d8f521e5ad40aeff450846d1d98d55b314295ab7e886',
    'neuron/runtime_types.rs':'aa749ffba947dc4f48f2fd5d248ceff288befccff75b6a8207d6cedc9f6bc4fb',
    'main.rs':'6c73423954c9673b94c56aeeec994667ef28c9a60fbfce817ac1bd30bf0ae51b',
    'cells.rs':'2d6d5298b6906cf752aa683a6ed385a081bd1455b6d1b6f7f9ec69594ac87982',
    'state.rs':'008f808387002e57433991f7ab2b8a86305223e9e622120cce6f865b90e86e3f',
    'route.bin':'53754da632d3f0810f579b0aaa9813c560faf3ac02d0b21b467e558a9a5b1b76',
    'batch.hca':'f51fe40f2c3aa5becb5d506b8d5958ea0d590890fa7f03f701a39386ec9d59d1',
}
TRACE = '6267f25814ac95494d673b584e8e50c3f60ae697c705b043176b938240aa6ded'
CONTROL = b'CONTROL 320 5 259 6 17 17 68 DENY_ALL\n'
REJECT = b'REJECT DENY_ALL\n'


def require(ok):
    if not ok:
        raise ValueError('organ bridge mismatch')


def checksum(b):
    return sha256(b).hexdigest()


def unique(pairs):
    out = dict(pairs)
    require(len(out) == len(pairs))
    return out


def validate(files):
    require(set(files) == set(PINS))
    for name, pin in PINS.items():
        if checksum(files[name]) != pin:
            raise ValueError('unpinned file '+name)


def prepare(neuron, types):
    from reference import reference
    packet, table, trace, ref = reference()
    require(ref == json.loads((HERE/'REFERENCE.json').read_bytes()))
    require(checksum(trace) == TRACE)
    files = {'batch.hca':packet, 'route.bin':table}
    for name in PINS:
        if name in files:
            continue
        if '/' in name:
            package, file = name.split('/')
            base = neuron if package == 'neuron' else types
            path = Path(base) / 'codex-rs' / ('hepta-'+package) / 'src' / file
        else:
            path = HERE/name
        files[name] = path.read_bytes()
    validate(files)
    return files


def pack(files):
    # No archive paths are extracted. Only exact allowlisted names and bytes can be built.
    validate(files)
    chunks = {k:(v.decode('utf8') if k.endswith('.rs') else v.hex()) for k,v in files.items()}
    return gzip.compress(json.dumps(chunks, sort_keys=True, separators=(',',':')).encode(), mtime=0)


def unpack(data):
    require(len(data) <= 100000)
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
        raw = stream.read(300001)
    require(len(raw) <= 300000)
    parsed = json.loads(raw, object_pairs_hook=unique)
    require(set(parsed) == set(PINS))
    files = {k:(v.encode('utf8') if k.endswith('.rs') else bytes.fromhex(v)) for k,v in parsed.items()}
    validate(files)
    return files


def stage(root, files):
    validate(files)
    def put(name, data):
        path = root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data.encode() if type(data) is str else data)
    def manifest(name, deps):
        return '[package]\nname="'+name+'"\nversion="0.1.0"\nedition="2021"\n[dependencies]\n'+deps
    put('types/Cargo.toml', manifest('codex-hepta-types','sha2="=0.10.9"\n'))
    put('neuron/Cargo.toml', manifest('codex-hepta-neuron','codex-hepta-types={path="../types"}\n'))
    put('Cargo.toml', manifest('organ-bridge',
        'codex-hepta-types={path="types"}\ncodex-hepta-neuron={path="neuron"}\n'))
    for key, value in files.items():
        if key in ('batch.hca','neuron/runtime_types.rs'):
            continue
        put(key.replace('/','/src/') if '/' in key else 'src/'+key,value)
    mods = ('bounded','identity','digest','canonical_digest','cell_role')
    put('types/src/lib.rs',''.join('pub mod '+m+'; pub use '+m+'::*;\n' for m in mods))
    # As in check_stem.rust_slice, the unused constructor needs only two fields.
    # The actual caller uses SharedEncoderOwnerV1::new.
    runtime = files['neuron/runtime_types.rs'].decode()
    parts = []
    for marker in ('pub fn canonical_feature_vector_digest_v1(', 'fn digest_q24_vector('):
        start = runtime.index(marker)
        parts.append(runtime[start:runtime.index('\n}',start)+2])
    put('neuron/src/lib.rs','use codex_hepta_types::{Digest32,Generation};\n'
        'pub struct NeuronRuntimeConfigV1 {pub encoder_digest:Digest32,pub generation:Generation}\n'
        'mod shared_encoder; pub use shared_encoder::*;\n'+'\n'.join(parts)+'\n')


def summary(trace):
    rows = trace.decode('ascii').splitlines()
    require(len(rows) == 17 and checksum(trace)==TRACE)
    return dict(schema='hepta.organ-bridge.rust.v1', authority='DENY_ALL', executed=False,
                external_actions=0, scope='pinned repository modules in isolated crates',
                sha2='0.10.9', source_and_input_pins=PINS,
                runner_sha256=checksum(Path(__file__).read_bytes()),
                trace_sha256=checksum(trace), final_chain=rows[-1].split()[-1],
                requests=11, restorations=6, actives_final=0, typed_receipts=68,
                positive_forwards=17, subscribers=4, unknown_subscriber_denials=17,
                controls={'wire':320, 'binding':5, 'authority_or_role':259, 'replay_and_undo':6},
                identical_positive_runs=2, rejected_external_packets=3)


def run(files):
    with tempfile.TemporaryDirectory(prefix='organ-bridge-') as tmp:
        root = Path(tmp)
        stage(root,files)
        env = dict(os.environ,CARGO_NET_OFFLINE='true',CARGO_TARGET_DIR=str(root/'target'))
        def call(*args,data=b''):
            return subprocess.run(args, input=data, cwd=root, env=env, check=True,
                                  timeout=180, stdout=subprocess.PIPE).stdout
        version = call('rustc','--version').decode().strip()
        call('cargo','build','--offline','--quiet')
        binary = str(root/'target/debug/organ-bridge')
        packet = files['batch.hca']
        trace = call(binary,data=packet)
        require(trace == call(binary,data=packet))
        if not trace.endswith(CONTROL) or checksum(trace[:-len(CONTROL)]) != TRACE:
            raise RuntimeError('unexpected trace '+repr(trace[:900])+' ... '+repr(trace[-150:]))
        edited = bytearray(packet)
        edited[60] ^= 1
        edited[285:] = sha256(edited[8:285]).digest()
        for bad in (packet[:-1],packet+b'\x00',bytes(edited)):
            require(call(binary,data=bad)==REJECT)
        receipt = summary(trace[:-len(CONTROL)])
        receipt.update(rustc=version,lock_sha256=checksum((root/'Cargo.lock').read_bytes()))
        return receipt


def verify(path):
    from reference import reference
    _, _, trace, ref = reference()
    require(ref == json.loads((HERE/'REFERENCE.json').read_bytes()))
    got = json.loads(Path(path).read_bytes(),object_pairs_hook=unique)
    check = summary(trace)
    check.update(rustc=got['rustc'], lock_sha256=got['lock_sha256'])
    require(got['rustc'].startswith('rustc ') and len(bytes.fromhex(got['lock_sha256'])) == 32)
    require(json.dumps(check,sort_keys=True) == json.dumps(got,sort_keys=True))
    return dict(status='matched', expected_trace_sha256=TRACE, authority='DENY_ALL')


if __name__=='__main__':
    args = sys.argv[1:]
    if len(args) in (2,3) and args[0]=='pack':
        sys.stdout.buffer.write(pack(prepare(args[1],args[-1])))
    elif args==['run']:
        print(json.dumps(run(unpack(sys.stdin.buffer.read(100001))),indent=2,sort_keys=True))
    elif len(args)==2 and args[0]=='verify':
        print(json.dumps(verify(args[1]),sort_keys=True))
    else:
        raise SystemExit('bridge.py pack REPO [TYPES_REPO] > files.gz | run < files.gz | verify RUST.json')
