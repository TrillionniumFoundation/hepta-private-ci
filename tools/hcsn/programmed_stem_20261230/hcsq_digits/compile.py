"""Locked upstream Cargo slice and explicit 384-wide heads, no host dispatch."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'hcsq_bridge'))
from build import pinned, require, stage_reader, REF
from examples import W, load, make, oracle

Q=1<<24
MODES=('pen','optical','voice')


def digest(b):
    return sha256(b).hexdigest()


def compile_reader(work,root):
    src=pinned(root)
    # Reuse the locked bridge layout inside this new temporary directory.
    ty=work/'types'
    (ty/'src').mkdir(parents=True)
    (ty/'Cargo.toml').write_text('[package]\nname="codex-hepta-types"\nversion="0.1.0"\nedition="2021"\n'
                                 '[dependencies]\nsha2="=0.10.9"\n')
    mods=('bounded','identity','digest','canonical_digest','cell_role')
    for m in mods:
        (ty/'src'/(m+'.rs')).write_text(src[m+'.rs'])
    (ty/'src/lib.rs').write_text(''.join('pub mod '+m+'; pub use '+m+'::*;\n' for m in mods))
    project=work/'reader'
    stage_reader(project,src)
    (project/'src/main.rs').write_bytes((HERE/'digits.rs').read_bytes())
    env=dict(os.environ,TMPDIR=str(work),CARGO_NET_OFFLINE='true',
             CARGO_TARGET_DIR=str(work/'target'),RUSTUP_NO_UPDATE_CHECK='1')
    subprocess.run(['cargo','build','--release','--quiet','--offline'],cwd=project,check=True,env=env,timeout=120)
    exe=work/'target/release/hcsq-bridge'
    pin=digest(exe.read_bytes())
    def run(bank):
        data=json.dumps(bank,separators=(',',':')).encode()
        return json.loads(subprocess.run([str(exe),pin],input=data,stdout=subprocess.PIPE,
                          cwd=work,check=True,timeout=120,env=env).stdout)
    return run,digest((project/'Cargo.lock').read_bytes())


def profile(mode,keys):
    return digest(b'lab.hia.flatten.v1\x00'+mode.encode()+b'\x00row-major-1x384-drop-coordinates\x00'+
                  keys.astype('>i4').tobytes())


def prepare(work,mode,keys):
    old=next(x for x in load() if x['mode']==mode)
    original=make(work,old)
    wire,_=oracle(original, W)
    (work/(digest(wire)+'.hcsq')).write_bytes(wire)
    require(keys.shape==(4,10,384))
    p=profile(mode,keys)
    def field(label):
        return digest(label+bytes.fromhex(p))
    pins=[]
    for j,t in enumerate(keys.reshape(40,384)):
        obj=dict(schema='hepta.sequence-reader.head.v1',cell_id=f'digit.h{j}',
            encoder_digest=field(b'encoder'),tokenizer_digest=field(b'none'),
            normalizer_digest=field(b'normalize'),quantization_digest=field(b'q24-rne'),
            preprocessing_digest=field(b'one-row-384'),adapter_digest=field(b'flat'),
            modality=old['modality'].lower(),attention='causal',
            query_q24=[0]*384,key_q24=[0]*384,value_q24=t.tolist(),local_q24=t.tolist(),bias_q24=0)
        raw=json.dumps(obj,sort_keys=True,separators=(',',':')).encode()
        pin=digest(raw)
        (work/('w'+pin+'.json')).write_bytes(raw)
        pins.append(pin)
    return dict(mode=mode,profile=p,pins=pins,samples=[old['values_q24']],
                old_pin=original['artifacts'][0],old_wire=digest(wire))
