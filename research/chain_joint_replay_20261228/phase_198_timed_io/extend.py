"""One matched replay of the three DELETE selectors, limited to this test binary's sync calls."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import zlib

home=Path.home()
w=home/'work'/'pon-joint-660e56d-a09f6a4-ce49'/'step191a-journal'
tmp=w/'tmp'
cwd=w/'first/trillionnium/crates/trnm-data-availability'
p=w/'case-first/trnm_data_availability-977febcec44511c8'
target='1ce7a71f52cb8c0de194a5fa8e92a5875d2df254'
binary='6d881c8dd86aa6c6be29cc95d826ea55d6455c7ff1343cc16a3053a310967970'
roster='aff7c61c74e6fd05be77b8ce28ecfb69e72ab255584fac8cf262c229f2426145'
os.umask(0o077)
os.nice(10)
env=dict(PATH='/usr/local/bin:/usr/bin:/bin',HOME=str(home),TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp),
    LANG='C.UTF-8',LC_ALL='C.UTF-8',TRNM_TRACE_DISCOVERY_BUDGET='1',TC_LAB_JOURNAL='delete',
    GIT_NO_LAZY_FETCH='1',GIT_OPTIONAL_LOCKS='0',GIT_ALLOW_PROTOCOL='file',GIT_CONFIG_GLOBAL='/dev/null',
    GIT_CONFIG_NOSYSTEM='1',GIT_TERMINAL_PROMPT='0')
sha=lambda b:hashlib.sha256(b).hexdigest()
def command(args):
    return subprocess.check_output(args,cwd=cwd,env=env,timeout=90)
def placement():
    dev=tmp.stat().st_dev
    obs=command(['findmnt','-nro','FSTYPE,MAJ:MIN','-T',str(tmp)]).decode().strip()
    assert obs==f'ext4 {os.major(dev)}:{os.minor(dev)}'=='ext4 259:2'
    assert sha(p.read_bytes())==binary
    return obs
def preflight():
    assert command(['git','write-tree','--missing-ok']).decode().strip()==target
    assert sha(command([str(p),'--list','--format','terse']))==roster
    print('ready',target,binary,roster,placement(),flush=True)

preflight()
out=w/'pair197extended'
out.mkdir(mode=0o700)
before=(w/'attempts.jsonl').read_bytes()
items=[json.loads(line)for line in before.splitlines()]
cases=[r for r in items if r['label']in ('delete-test-10','delete-test-11','delete-test-12')]
assert len(items)==26 and [r['label']for r in cases]==['delete-test-10','delete-test-11','delete-test-12']
assert all(r['sha256']==binary and r['binary']==p.name for r in cases)
flags=['-ff','-qq','-ttt','-T','-y','-e','trace=fsync,fdatasync','-e','signal=none']
def trial(case,tracer,slot):
    index=case['label'].split('-')[-1]
    name=slot+'-'+('sync-' if tracer else 'base-')+index
    program=[str(p),*case['argv']]
    if tracer:
        program=[tracer,*flags,'-o',str(out/(name+'-thread')),*program]
    log=out/(name+'.log')
    fs=placement()
    print('begin',name,time.strftime('%FT%TZ',time.gmtime()),flush=True)
    t0=time.monotonic_ns()
    with log.open('xb')as f:
        result=subprocess.run(program,cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=560)
    elapsed=time.monotonic_ns()-t0
    raw=log.read_bytes()
    assert placement()==fs
    record=dict(name=name,original=case['label'],argv=case['argv'],device=fs,binary=binary,trace=bool(tracer),
                invocation_ns=elapsed,rc=result.returncode,log_sha256=sha(raw),bytes=len(raw))
    if tracer:
        record['flags']=flags
        traces=[]
        for q in sorted(out.glob(name+'-thread.*')):
            assert q.is_file() and not q.is_symlink()
            data=q.read_bytes()
            if not data:continue
            view=data.replace(os.fsencode(tmp),b'$TMP')
            assert os.fsencode(home)not in view
            traces.append(dict(thread=int(q.suffix[1:]),original_sha256=sha(data),view_sha256=sha(view),calls=view.decode()))
        record['syncs']=traces
    with (out/'calls.jsonl').open('a')as f:f.write(json.dumps(record,sort_keys=True)+'\n')
    print('end',name,result.returncode,elapsed,sha(raw),len(record.get('syncs',[])),time.strftime('%FT%TZ',time.gmtime()),flush=True)
    assert result.returncode in (0,101) and bool(b'test result: ok. 1 passed;' in raw)==(result.returncode==0)
    return result.returncode
tracer=shutil.which('strace',path=env['PATH'])
available=False
if tracer:
    # Verify local access only on this test binary's listing invocation.
    probe=subprocess.run([tracer,*flags,'-o',str(out/'tool-check'),str(p),'--list','--format','terse'],
            env=env,cwd=cwd,capture_output=True,timeout=60)
    available=probe.returncode==0 and sha(probe.stdout)==roster
    print('check',probe.returncode,sha(probe.stdout),sha(probe.stderr),flush=True)
    if available:
        print('tool',command([tracer,'--version']).decode().splitlines()[0],flush=True)

print('instrumentation',bool(tracer),available,flush=True)
assert available
codes=[]
for session,labels in [('1','BA'),('2','BAAB')]:
    first=3 if session=='1' else 1
    for position,letter in enumerate(labels,first):
        slot=session+str(position)
        print('slot',slot,letter,flush=True)
        codes.extend(trial(c,tracer if letter=='B' else None,slot) for c in cases)
    preflight()
    print('batch',session,codes,flush=True)
assert before==(w/'attempts.jsonl').read_bytes()
preflight()
print('completed',codes,'prior_attempts_sha256',sha(before),flush=True)
