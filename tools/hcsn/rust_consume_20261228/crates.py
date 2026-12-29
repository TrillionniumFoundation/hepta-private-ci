"""Assemble a fresh offline test workspace using only the pinned three source trees."""
from hashlib import sha1,sha256
from pathlib import Path
import json
import os
import subprocess
import tempfile

TOML = """
[workspace]
members = ["hepta-neuron", "hepta-types", "hepta-infer-core"]
resolver = "3"
[workspace.package]
license = "Apache-2.0"
version = "0.0.0"
edition = "2024"
[workspace.dependencies]
serde = "1"
serde_json = "1"
sha2 = "=0.10.9"
pretty_assertions = "=1.4.1"
[workspace.lints.rust]
unsafe_code = "forbid"
"""


def materialize(out,roots,pins,provided):
    written = {}
    missing = []
    for k,pin in pins.items():
        rel = Path(k)
        if rel.is_absolute() or '..' in rel.parts or rel.parts[0] not in {
                'hepta-neuron','hepta-infer-core','hepta-types'}:
            raise ValueError('source path')
        for p in [None,*roots]:
            if p is None:
                if k not in provided:
                    continue
                b = provided[k].encode()
            else:
                file = p/rel
                if not file.is_file() or file.is_symlink() or not file.resolve().is_relative_to(p.resolve()):
                    continue
                b = file.read_bytes()
            if sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==pin:
                dest = out/rel
                dest.parent.mkdir(exist_ok=True,parents=True)
                dest.write_bytes(b)
                written[k] = sha256(b).hexdigest()
                break
        else:
            missing.append(k)
    if missing:
        raise RuntimeError(['missing source',len(missing),missing[:25]])
    (out/'Cargo.toml').write_text(TOML)
    print('pinned',len(written),sha256(json.dumps(written,sort_keys=True).encode()).hexdigest(),flush=True)


def cargo(root,*args):
    env = dict(os.environ,CARGO_NET_OFFLINE='true',CARGO_TARGET_DIR=str(root/'target'))
    p = subprocess.run(['cargo',*args],cwd=root,env=env,text=True,capture_output=True,timeout=450)
    if p.returncode:
        raise RuntimeError((p.stdout[-800:],p.stderr[-1400:]))
    return p.stdout


def smoke(root):
    output = cargo(root,'test','-p','codex-hepta-neuron','--lib','--offline','-j','2')
    print([s for s in output.splitlines() if 'test result:' in s or 'running ' in s],flush=True)
    print('tested cells',sum('cell_head::' in s and 'ok' in s for s in output.splitlines()),
          'tested encoders',sum('shared_encoder::' in s and 'ok' in s for s in output.splitlines()),flush=True)
