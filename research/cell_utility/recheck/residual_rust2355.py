"""Isolated offline build of upstream residual modules and their five tests."""
import base64
import hashlib
import json
import lzma
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib

REV = '3538ca3c7a2e6544c618456e1bb91143a8cc0782'
PR = 'codex-rs/hepta-neuron/'
TYPES = 'codex-rs/hepta-types/src/'
MANIFEST = """[package]
name = "residual-replay"
version = "0.0.0"
edition = "2024"
publish = false
[dependencies]
codex-hepta-types = {path="types"}
serde = {version="=1.0.230",features=["rc","derive"]}
serde_json = "=1.0.157"
[dev-dependencies]
pretty_assertions = "=1.4.1"
"""
TYPE_MANIFEST = """[package]
name = "codex-hepta-types"
version = "0.0.0"
edition = "2024"
publish = false
[dependencies]
sha2 = "=0.10.9"
"""


def collect(repo):
    def git(*args):
        return subprocess.check_output(['git','--no-lazy-fetch','-C',repo,*args]).decode()
    paths = ['src/memory_residual_'+s+'.rs' for s in ('cell','wire','cell_tests')]
    paths += [f'tests/fixtures/residual-memory/seed-{i}-{m}.json'
              for i in (731,732,733) for m in ('semantic','skill')]
    files = {p:git('show',REV+':'+PR+p) for p in paths}
    for name in git('ls-tree','-r','--name-only',REV+':'+TYPES.rstrip('/')).splitlines():
        if name.endswith('.rs') and not name.startswith('bin/'):
            files['types/src/'+name] = git('show',REV+':'+TYPES+name)
    files['Cargo.toml'] = MANIFEST
    files['types/Cargo.toml'] = TYPE_MANIFEST
    files['src/lib.rs'] = ('#![forbid(unsafe_code)]\nmod memory_residual_cell;\n'
                           'mod memory_residual_wire;\npub use memory_residual_cell::*;\n')
    return files


def pack(files):
    body = json.dumps(files,sort_keys=True,separators=(',',':')).encode()
    return base64.b64encode(lzma.compress(body)).decode()


def execute(files, extra=()):
    cargo = shutil.which('cargo') or str(Path.home()/'.cargo/bin/cargo')
    digest = lambda data: hashlib.sha256(data).hexdigest()
    record = dict(revision=REV,inputs={p:digest(s.encode()) for p,s in sorted(files.items())})
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for p,src in files.items():
            if Path(p).is_absolute() or '..' in Path(p).parts:
                raise ValueError(p)
            path = root/p
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(src.encode())
        env = dict(os.environ,PATH=str(Path(cargo).parent)+os.pathsep+os.environ['PATH'],
                   CARGO_NET_OFFLINE='true',CARGO_BUILD_JOBS='2',CARGO_TARGET_DIR=str(root/'target'))
        for cmd in ('cargo','rustc'):
            record[cmd] = subprocess.check_output([cmd,'--version'],cwd=td,env=env,text=True).strip()
        start = time.monotonic_ns()
        r = subprocess.run([cargo,'test','--offline','--lib','-q',*extra],cwd=td,env=env,
                           capture_output=True,text=True,timeout=72)
        record.update(exit=r.returncode,elapsed_ns=time.monotonic_ns()-start,report=r.stdout.strip())
        if r.returncode:
            raise RuntimeError(r.stderr[-1500:]+' '+r.stdout[-500:])
        if not extra and '5 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out' not in r.stdout:
            raise ValueError('unexpected coverage')
        lock = (root/'Cargo.lock').read_bytes()
        record.update(lock=digest(lock),dependencies={p['name']:p['version']
                      for p in tomllib.loads(lock.decode())['package']})
    return record


if __name__=='__main__':
    material = collect(sys.argv[1])
    if sys.argv[2:]==['--pack']:
        print(pack(material))
    else:
        print(json.dumps(execute(material),sort_keys=True,indent=2))
