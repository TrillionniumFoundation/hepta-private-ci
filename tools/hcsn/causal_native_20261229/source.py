"""Validate a pristine copy of the registered codex-rs regular files before patching."""
from pathlib import Path
import argparse
import hashlib
import json

HOST='f49b329c57c5ac812d5a6dbf1a5c3675b64e538c'
TREE='0a492d6f3207afb37e70f2963dc75603cec70870'
REGULAR='8b1fd92a82ff9166131a74cfc2a2e7ed6f78566c41ceab0ef0ff000678088873'
COUNT=10449


def oid(f):
    data=f.read_bytes()
    return hashlib.sha1(b'blob '+str(len(data)).encode()+bytes(1)+data).hexdigest()


def verify(folder):
    m={f.relative_to(folder).as_posix():oid(f)
       for f in folder.rglob('*') if f.is_file() and not f.is_symlink()}
    h=hashlib.sha256(json.dumps(m,sort_keys=True).encode()).hexdigest()
    if h!=REGULAR or len(m)!=COUNT:
        raise ValueError('expected pristine regular-file subset of codex-rs')
    return dict(host=HOST,tree=TREE,regular_files=len(m),manifest_sha256=h)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('codex_rs',type=Path)
    print(json.dumps(verify(p.parse_args().codex_rs)))
