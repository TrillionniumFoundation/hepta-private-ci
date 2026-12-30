"""Restore an isolated three-crate build from the pinned sources. No network access.
Input: codex-rs directory from the repository. Does not edit the source checkout.
"""
from pathlib import Path
import os
import hashlib
import json
import shutil
import subprocess as sp
import argparse
import sys
import zipfile
ROOT=Path(__file__).resolve().parent

def must(ok,label):
    if not ok:
        raise ValueError(label)


def restore(source,work):
    work.mkdir(parents=True,exist_ok=False)
    index=json.loads((ROOT/'native_objects.json').read_bytes())
    must(len(index)==234 and len(set(t['path'] for t in index))==234,"count")
    for spec in index:
        rel=Path(spec['path'])
        must(not rel.is_absolute() and '..' not in rel.parts and
             rel.parts[0] in ('hepta-types','hepta-infer-core','hepta-neuron'),"source")
        raw=(source/rel).read_bytes()
        must(len(raw)==spec['n'] and hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest()==spec['sha'],str(rel))
        q=work/rel
        q.parent.mkdir(parents=True,exist_ok=True)
        q.write_bytes(raw)
    for f in ('Cargo.toml','Cargo.lock'):
        shutil.copyfile(ROOT/'native'/f,work/f)
    receipt=json.loads((ROOT/'results/native_suite.json').read_bytes())
    must(hashlib.sha256((work/'Cargo.lock').read_bytes()).hexdigest()==receipt['lock_sha256'],"lock")
    p=work/'hepta-neuron/examples'
    p.mkdir(exist_ok=True)
    shutil.copyfile(ROOT/'av_native.rs',p/'av_native.rs')
    return receipt


def carrier(work):
    source=ROOT/'results/role_time_exact.zip'
    must(hashlib.sha256(source.read_bytes()).hexdigest()=='8e407eb2259710a3c5ce102b1e8af8a17a70ed15f299a29052e8a6d788c83dde',"package")
    dest=work/'kit'
    with zipfile.ZipFile(source) as arc:
        for n in arc.namelist():
            must(n and not Path(n).is_absolute() and '..' not in Path(n).parts,"archive path")
        arc.extractall(dest)
    kits=list(dest.rglob('role_stream.py'))
    must(len(kits)==1,"carrier")
    return kits[0].parent


def run(args):
    root=args.workspace.resolve()
    receipt=restore(args.source,root)
    (root/'tmp').mkdir()
    env=dict(os.environ,CARGO_NET_OFFLINE='true',RUST_TEST_THREADS='3',CARGO_BUILD_JOBS='3',
             CARGO_TARGET_DIR=str(root/'target'),TMPDIR=str(root/'tmp'))
    cargo=shutil.which('cargo') or str(Path.home()/'.cargo/bin/cargo')
    def invoke(cmd):
        return sp.run([cargo,'--offline',*cmd],cwd=root,env=env,check=True,capture_output=True).stdout
    invoke(['check','--locked','--workspace','--tests'])
    if args.tests:
        import re
        raw=invoke(['test','--workspace','--locked','--no-fail-fast']).decode()
        found=sorted(tuple(map(int,r)) for r in re.findall(
            r'test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored',raw))
        expected=sorted((v['passed'],v['failed'],v['skipped']) for v in receipt['counts'])
        must(found==expected,"ordinary tests")
        extra=invoke(['test','--locked','-p','codex-hepta-infer-core','--lib',
                     'bounded_single_writer_history','--','--ignored','--nocapture'])
        must(b'test result: ok. 1 passed' in extra,"history test")
    invoke(['build','--locked','-p','codex-hepta-neuron','--example','av_native'])
    test=sp.run([sys.executable,'-I','-B',str(ROOT/'av_rust.py'),str(carrier(root)),
                 str(root/'target/debug/examples/av_native')],env=env,capture_output=True,check=True)
    data=json.loads(test.stdout)
    must(data==json.loads((ROOT/'results/av_rust.json').read_bytes()),"recorded projection")
    return dict(objects=receipt['objects'],tests_executed=args.tests,result=data)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('source',type=Path,help='codex-rs source directory')
    cli.add_argument('workspace',type=Path,help='new build directory')
    cli.add_argument('--tests',action='store_true')
    try:
        print(json.dumps(run(cli.parse_args()),indent=2,sort_keys=True))
    except sp.CalledProcessError as exc:
        sys.stderr.buffer.write((exc.stderr or b'')[-2000:])
        raise
