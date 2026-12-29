"""A separate, existing CDP1 signed two-rendezvous regression in the same #202 binary."""
import base64, hashlib, json, os, subprocess, time, zlib
from pathlib import Path
w=Path.home()/'work'/'pon-joint-660e56d-a09f6a4-ce49'/'step202-client'
tmp=w/'tmp'
work=w/'source'/'trillionnium/crates/trnm-data-availability'
p=w/'case-client'/'trnm_data_availability-977febcec44511c8'
env=dict(PATH='/usr/local/bin:/usr/bin:/bin',HOME=str(Path.home()),TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp),
         LANG='C.UTF-8',LC_ALL='C.UTF-8',GIT_OPTIONAL_LOCKS='0',GIT_NO_LAZY_FETCH='1',
         GIT_ALLOW_PROTOCOL='file',GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1',GIT_TERMINAL_PROMPT='0')
os.umask(0o077)
os.nice(10)
sha=lambda b:hashlib.sha256(b).hexdigest()
def cmd(*args):
    return subprocess.check_output(args,cwd=work,env=env,timeout=60)
def assert_state():
    assert cmd('git','write-tree','--missing-ok').decode().strip()=='b83ec8ca57a014eaebce216e3daa77e5127c1b09'
    assert cmd('git','diff','--name-only')==b''
    assert sha((work/'src/cell/discovery/sequence_tests.rs').read_bytes())=='9a8212d76afa9ee3f663a8ad33f953f1635b36ecbccf8396d02b100f0bea155b'
    dev=tmp.stat().st_dev
    disk=cmd('findmnt','-nro','FSTYPE,MAJ:MIN','-T',str(tmp)).decode().strip()
    assert disk==f'ext4 {os.major(dev)}:{os.minor(dev)}'=='ext4 259:2'
    exe=sha(p.read_bytes())
    assert exe=='11c6135a0d722136cf5518ed7894f3f5eb54174d952703f16960bc531c6a96aa'
    roster=cmd(str(p),'--list','--format','terse')
    assert sha(roster)=='389d013247e381726a9491bbb35ea7b4edb36fac5166867a6d4c69645527f85d'
    assert roster.decode().splitlines().count(name+': test')==1
    return dict(disk=disk,exe_sha256=exe,roster_sha256=sha(roster))
name='cell::discovery::sequence_tests::tcp_two_bootstraps_newer_owner_sequence_never_dials_superseded_endpoint'
args=[name,'--exact','--nocapture','--test-threads=1']
info=assert_state()
print('begin',info,name,flush=True)
start=time.monotonic_ns()
dest=w/'two-bootstraps.log'
with dest.open('xb')as fd:
    run=subprocess.run([str(p),*args],cwd=work,env=env,stdout=fd,stderr=subprocess.STDOUT,timeout=560)
elapsed=time.monotonic_ns()-start
assert info==assert_state() and run.returncode in (0,101)
raw=dest.read_bytes()
assert b'/home/'not in raw and b'/Users/'not in raw
doc=dict(**info,argv=args,exit=run.returncode,log=raw.decode(),log_sha256=sha(raw),elapsed_ns=elapsed)
packed=json.dumps(doc,sort_keys=True).encode()
print('outcome',run.returncode,elapsed,sha(raw))
print('seal',sha(packed),base64.b64encode(zlib.compress(packed,9)).decode())
