"""Attach one offline experiment to a fresh, verified codex-rs test copy."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'causal_native_20261229'))
from run import H,build,command,require

EXPECTED={'causal_execute.rs':'211739d9f5d40c63ce6aac4761f69c32c19982fc8d6f1abf9b3d63c4b4e60c80',
          'vectors.json':'9c67618506b9b3df65045571e8fb88343c91d0bcaee37852d11f17cb8c2e96fc'}
PARENT='43196b58894989dfd4c2e748ff362adf39034e8170965f5e993ea7368e41221b'
BIND='6a3ee6df93b5293d897621fa69da257f891638915a51327b8a1000f50e74a442'
DENSE='causal_registered::dense::dense_cell_executes'
CLOCK='causal_registered::worker::reopen::registered_bound_clock'
ATTACH=b'\n#[path = "causal_execute.rs"]\nmod dense;\n'


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def attach(src):
    parent=src/'causal_registered.rs'
    require(sha(parent)==PARENT and parent.stat().st_nlink==1,'unexpected parent')
    with parent.open('ab') as f:f.write(ATTACH)
    for path,expected in EXPECTED.items():
        with (src/path).open('xb') as f:f.write((ROOT/path).read_bytes())
        require(sha(src/path)==expected,path)


def run(args):
    binary=args.bin.resolve()
    out=args.new_directory.resolve()
    env=dict(os.environ,PATH=str(binary)+os.pathsep+os.environ['PATH'],
             CARGO_NET_OFFLINE='true',CARGO_INCREMENTAL='0',CARGO_PROFILE_TEST_DEBUG='0',
             CARGO_BUILD_JOBS='4',CARGO_TARGET_DIR=str(out/'target'),TMPDIR=str(out/'tmp'))
    require(command([binary/'rustc','-V'],ROOT,env).startswith('rustc 1.96.0 '),'rustc')
    rs,_=build(args.checkout.resolve(),out,3 if args.clock else 1,env)
    (out/'tmp').mkdir(mode=0o700)
    src=rs/'hepta-neuron/src'
    flags=[]
    test=CLOCK if args.clock else DENSE
    if args.clock:
        for patch in ('causal_timed_20261229/sample.patch','causal_clockbind_20261229/clockbind.patch'):
            command(['git','apply',str(H/patch)],out,env)
        require(sha(src/'causal_reopen.rs')==BIND,'timing source')
    else:
        require(args.weights is not None,'pass --weights')
        env['HCSN_TEST_ROOT']=str(args.weights.resolve())
        flags=['--config','profile.test.package.codex-hepta-neuron.opt-level=3']
        attach(src)
    cmd=[binary/'cargo','test','--offline','--locked',*flags,'-p','codex-hepta-neuron','--lib']
    options=['--','--test-threads=4','--nocapture'] if args.all else [test,'--','--exact','--nocapture']
    output=command([*cmd,*options],rs,env)
    count=(350 if args.clock else 349) if args.all else 1
    require(test in output and f'test result: ok. {count} passed; 0 failed; 0 ignored;' in output,'test result')
    print(json.dumps(dict(test=test,passed=count,
            lines=[x[x.index('DENSE '):] for x in output.splitlines() if 'DENSE ' in x])))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ['checkout','new_directory','bin']:p.add_argument(name,type=Path)
    p.add_argument('--weights',type=Path)
    p.add_argument('--all',action='store_true')
    p.add_argument('--clock',action='store_true')
    run(p.parse_args())
