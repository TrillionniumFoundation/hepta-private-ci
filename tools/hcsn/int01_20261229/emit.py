"""Prepare a readable, one-shot stdin program with an inert compressed patch as data."""
from pathlib import Path
import base64
import bz2
import json
import argparse
from hashlib import sha256

HERE=Path(__file__).resolve().parent
REPORT=HERE.parents[2]/'research/hcsn_int01_20261229'


def template(diagnostics):
    raw=(HERE/'job.py').read_text()
    if not diagnostics:
        return raw
    first=raw.index('        proc=subprocess.run(command,cwd=work')
    second=raw.index('        tests=re.findall',first)
    raw=raw[:first]+'        out,log,detail=diagnose(work,env,command)\n'+raw[second:]
    raw=raw.replace("prefix='cell-typed-study-'", "prefix='cell-typed-study-',dir=require_disk()")
    raw=raw.replace("receipt=dict(status=", "receipt=dict(diagnostics=detail,status=")
    return (HERE/'diagnostics.py').read_text()+'\n'+raw


def script(repo,folder,attached=None,diagnostics=False):
    old=(repo/'tools/hcsn/rust_consume_20261228/crates.py').read_bytes()
    if sha256(old).hexdigest()!='412bca6134cfa80faa3b9208b589b3ff8d2615c0e31ca043f7ced563bd420c46':
        raise ValueError('assembly source')
    base=(REPORT/'BASE.json').read_bytes()
    index=(folder/'TREE.json').read_bytes()
    blob=(folder/'COMMON.patch').read_bytes()
    if sha256(blob).hexdigest()!=json.loads(index)['patch_sha256']:
        raise ValueError('patch')
    src=old.decode().split('def cargo(')[0]+template(diagnostics)
    for var,b in [('base',base),('metadata',index),('diff',blob)]:
        src+='\n'+var+'=bz2.decompress(base64.b64decode('+repr(base64.b64encode(bz2.compress(b)))+', validate=True))\n'
        src+='ensure(sha('+var+')=='+repr(sha256(b).hexdigest())+','+repr('transport '+var)+')\n'
    if attached:
        src+='\nprovided='+repr(attached)+'\n'
    else:
        src+='\nprovided={}\n'
    src+="""
roots=[p/'codex-rs' for p in sorted(Path.home().glob('hepta*')) if (p/'codex-rs/hepta-neuron').is_dir()]
invoke(json.loads(base),json.loads(metadata),diff,roots,provided)
"""
    compile(src,'fixed-typed-cell','exec')
    return src.encode()


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('repo',type=Path)
    ap.add_argument('source',type=Path)
    ap.add_argument('output',type=Path)
    ap.add_argument('--lib',type=Path)
    ap.add_argument('--diagnose',action='store_true')
    args=ap.parse_args()
    attached={}
    if args.lib:
        from port import BASE,read
        key='hepta-neuron/src/lib.rs'
        attached[key]=read(args.lib,BASE[key])
    b=script(args.repo,args.source,attached,args.diagnose)
    with args.output.open('xb') as f:
        f.write(b)
    print(len(b),sha256(b).hexdigest())
