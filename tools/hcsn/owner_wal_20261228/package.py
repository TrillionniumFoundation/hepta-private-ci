"""Assemble the research-only example from checked source text."""
import argparse
import base64
import json
from hashlib import sha256
from pathlib import Path
import zlib

HERE=Path(__file__).resolve().parent
PREVIOUS=HERE.parent/'owner_witness_20261228'


def program(previous=PREVIOUS):
    def original(name,pin):
        data=(previous/name).read_bytes()
        if sha256(data).hexdigest()!=pin:
            raise ValueError(name)
        return data.decode()
    compiler=original('build.py','a2c6b38bb3b79d9afd8a6f67a719da4bea6ee6779986845f13e225b74db9b7df')
    compiler=compiler[:compiler.index('def adapt(')]+compiler[compiler.index('def compile_guard('):]
    fixture=original('trial.py','c73b30e4aadaaeb897d930f8a48036082455ecc1ff4b4e84a6fbaaf8d8a0600a')
    fixture=fixture[:fixture.index('def reboot_trial(')]
    pieces=[compiler,fixture,*[(HERE/f).read_text() for f in ('adapter.py','oracle.py','controller.py')]]
    pieces.append('guard='+repr((HERE/'wal.rs').read_text()))
    return '\n'.join(pieces)+'\n'


def load(previous=PREVIOUS):
    scope={}
    exec(compile(program(previous),'<owner wal>','exec'),scope)
    return scope


def suffix(previous=PREVIOUS):
    body=program(previous)+'run_wal(roots,pins,provided,files,guard,materialize,cargo)\n'
    packed=base64.b64encode(zlib.compress(body.encode(),9)).decode()
    return ('\nimport base64,zlib\nexec(zlib.decompress(base64.b64decode('+repr(packed)+')))\n').encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--previous',type=Path,default=PREVIOUS)
    args=p.parse_args()
    raw=suffix(args.previous)
    with args.output.open('xb') as f:
        f.write(raw)
    print(len(raw),sha256(raw).hexdigest())
