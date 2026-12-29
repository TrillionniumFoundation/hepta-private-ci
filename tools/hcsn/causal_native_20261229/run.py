"""Recreate each test tier from an immutable source subset in a fresh directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from source import verify

ROOT=Path(__file__).resolve().parent
H=ROOT.parent
BASE=H/'causal_integration_20261229'
WORKER=H/'causal_worker_20261229'
REOPEN=H/'causal_reopen_20261229'
CHAIN=[BASE,WORKER,REOPEN]
TESTS=['causal_registered::registered_physical_cell',
       'causal_registered::worker::registered_journal_handoff',
       'causal_registered::worker::reopen::registered_process_reopen']


def require(ok,msg):
    if not ok:raise ValueError(msg)


def command(args,cwd,env):
    return subprocess.run(args,cwd=cwd,check=True,text=True,stdout=subprocess.PIPE,env=env).stdout


def build(checkout,out,tier,env):
    require(not out.exists() and checkout.resolve() not in out.resolve().parents,'new destination')
    identity=verify(checkout)
    out.mkdir(mode=0o700)
    rs=out/'codex-rs'
    for f in checkout.rglob('*'):
        if f.is_symlink() or not f.is_file():continue
        dest=rs/f.relative_to(checkout)
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(f,dest)
        dest.chmod(0o755 if f.stat().st_mode&0o111 else 0o644)
    require(verify(rs)==identity,'copy changed')
    src=rs/'hepta-neuron/src'
    components=[('register.patch',['readouts.json','causal_registered.rs']),
                ('attach.patch',['causal_worker.rs']),('attach.patch',['causal_reopen.rs'])]
    for parent,(patch,names) in zip(CHAIN[:tier],components[:tier],strict=True):
        for item in names:
            with (src/item).open('xb') as f:f.write((parent/item).read_bytes())
        command(['git','apply','--check',str(parent/patch)],out,env)
        command(['git','apply',str(parent/patch)],out,env)
    known=json.loads((REOPEN/'LOCAL.json').read_bytes())['temporary_three_module_tree']
    hashes={name:hashlib.sha256((src/name).read_bytes()).hexdigest()
            for name in known if (src/name).is_file()}
    if tier==3:require(hashes==known,'attachment identity')
    return rs,hashes


def run(checkout,out,tier,toolchain,all_tests,timed=False):
    toolchain=toolchain.resolve()
    env=dict(os.environ,PATH=str(toolchain)+os.pathsep+os.environ['PATH'],
             CARGO_NET_OFFLINE='true',CARGO_INCREMENTAL='0',CARGO_PROFILE_TEST_DEBUG='0',
             CARGO_BUILD_JOBS='4',CARGO_TARGET_DIR=str(out.resolve()/'target'))
    version=command([toolchain/'rustc','-V'],ROOT,env).strip()
    require(version.startswith('rustc 1.96.0 '),'toolchain')
    rs,hashes=build(checkout,out,tier,env)
    tests=TESTS.copy()
    if timed:
        require(tier==3,'timing needs the process fixture')
        command(['git','apply',str(H/'causal_timed_20261229'/'sample.patch')],rs.parent,env)
        got=hashlib.sha256((rs/'hepta-neuron/src/causal_reopen.rs').read_bytes()).hexdigest()
        require(got=='0fc444a56c9f5a6f4077f83d9c3abac9d37baff476db4a63cbf5f56a8612a041','timing variant')
        hashes['causal_reopen.rs']=got
        tests[2]='causal_registered::worker::reopen::registered_timed_response'
    scratch=out.resolve()/'tmp'
    scratch.mkdir(mode=0o700)
    env['TMPDIR']=str(scratch)
    cmd=[toolchain/'cargo','test','--offline','--locked','-p','codex-hepta-neuron','--lib']
    name=tests[tier-1]
    args=['--','--test-threads=4'] if all_tests else [name,'--','--exact']
    output=command([*cmd,*args],rs,env)
    count=347+tier if all_tests else 1
    for test in (tests[:tier] if all_tests else [name]):
        require('test '+test+' ... ok' in output,'test was not executed')
    require(f'test result: ok. {count} passed; 0 failed; 0 ignored;' in output,'unexpected suite')
    print(json.dumps(dict(tier=tier,version=version,files=hashes,
                          summary=next(s for s in output.splitlines() if s.startswith('test result:')))))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('checkout',type=Path)
    p.add_argument('new_directory',type=Path)
    p.add_argument('bin',type=Path)
    p.add_argument('--tier',type=int,choices=[1,2,3],default=3)
    p.add_argument('--all',action='store_true')
    p.add_argument('--timed',action='store_true')
    args=p.parse_args()
    run(args.checkout,args.new_directory,args.tier,args.bin,args.all,args.timed)
