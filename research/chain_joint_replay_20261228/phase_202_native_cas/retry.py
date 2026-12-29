"""Recheck failed directory selectors with standard Rust panic backtrace; retain the first pass."""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import zlib

home=Path.home()
w=home/'work'/'pon-joint-660e56d-a09f6a4-ce49'/'step202-client'
tmp=w/'tmp'
work=w/'source/trillionnium/crates/trnm-data-availability'
os.umask(0o077)
os.nice(10)
env=dict(PATH='/usr/local/bin:/usr/bin:/bin',HOME=str(home),TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp),
    LANG='C.UTF-8',LC_ALL='C.UTF-8',RUST_BACKTRACE='1',GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',
    GIT_ALLOW_PROTOCOL='file',GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1',GIT_TERMINAL_PROMPT='0')
sha=lambda b:hashlib.sha256(b).hexdigest()
def cmd(*args):
    return subprocess.check_output(args,cwd=work,env=env,timeout=60)
def storage():
    dev=tmp.stat().st_dev
    observed=cmd('findmnt','-nro','FSTYPE,MAJ:MIN','-T',str(tmp)).decode().strip()
    assert observed==f'ext4 {os.major(dev)}:{os.minor(dev)}'=='ext4 259:2'
    return observed
def check():
    assert cmd('git','write-tree','--missing-ok').decode().strip()=='b83ec8ca57a014eaebce216e3daa77e5127c1b09'
    assert cmd('git','diff','--name-only')==b''
    return storage()
check()
before=(w/'attempts.jsonl').read_bytes()
original=[json.loads(line)for line in before.splitlines()]
assert len(original)==14
out=w/'backtrace'
out.mkdir(mode=0o700)
rows={}
attempts=[]
for i,entry in enumerate(original):
    if entry['rc']==0 or not entry['argv'][0].startswith('cell::discovery::directory::'):continue
    assert entry['rc']==101 and entry['argv'][1:]==['--exact','--nocapture','--test-threads=1']
    assert entry['label']=='client-test-'+str(i) and entry['file']==entry['label']+'.log'
    assert sha((w/entry['file']).read_bytes())==entry['output_sha256']
    exe=w/'case-client'/entry['binary']
    assert sha(exe.read_bytes())==entry['sha256']
    roster=cmd(str(exe),'--list','--format','terse').decode().splitlines()
    assert len(roster)==1003 and roster.count(entry['argv'][0]+': test')==1
    disk=storage()
    start=time.monotonic_ns()
    with (out/entry['file']).open('xb')as stream:
        call=subprocess.run([str(exe),*entry['argv']],cwd=work,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=500)
    duration=time.monotonic_ns()-start
    raw=(out/entry['file']).read_bytes()
    assert storage()==disk and sha(exe.read_bytes())==entry['sha256'] and call.returncode in (0,101)
    redacted=raw.replace((str(home)+'/').encode(),b'<HOME>/')
    rec=dict(index=i,argv=entry['argv'],binary_sha256=entry['sha256'],file=entry['file'],disk=disk,
             exit=call.returncode,elapsed_ns=duration,sha256=sha(raw),redacted_sha256=sha(redacted))
    attempts.append(rec)
    rows[entry['file']]=redacted.decode()
    print('backtrace',i,call.returncode,duration,sha(raw),flush=True)
check()
assert (w/'attempts.jsonl').read_bytes()==before
plain=json.dumps(dict(original_sha256=sha(before),attempts=attempts,logs=rows),sort_keys=True).encode()
assert b'/home/' not in plain and b'/Users/' not in plain
print('backtrace_seal',sha(plain),base64.b64encode(zlib.compress(plain,9)).decode())
