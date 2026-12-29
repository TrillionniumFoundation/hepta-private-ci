"""One reverse-order check of the two exact test-only selectors. No additional tracing."""
import base64,hashlib,json,os,subprocess,time,zlib
from pathlib import Path
w=Path.home()/'work'/'pon-joint-660e56d-a09f6a4-ce49'/'step202-client-query'
tmp=w/'tmp'
work=w/'source'/'trillionnium/crates/trnm-data-availability'
p=w/'case-query'/'trnm_data_availability-977febcec44511c8'
env=dict(PATH='/usr/local/bin:/usr/bin:/bin',HOME=str(Path.home()),TMPDIR=str(tmp),TMP=str(tmp),TEMP=str(tmp),
         LANG='C.UTF-8',LC_ALL='C.UTF-8',GIT_OPTIONAL_LOCKS='0',GIT_NO_LAZY_FETCH='1',
         GIT_ALLOW_PROTOCOL='file',GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1',GIT_TERMINAL_PROMPT='0')
os.umask(0o077)
os.nice(10)
sha=lambda b:hashlib.sha256(b).hexdigest()
def cmd(*args):
    return subprocess.check_output(args,cwd=work,env=env,timeout=60)
def check():
    assert cmd('git','write-tree','--missing-ok').decode().strip()=='ffe95bf4e508198cd291f5899e2253c095aed3b2'
    assert cmd('git','diff','--name-only')==b''
    dev=tmp.stat().st_dev
    disk=cmd('findmnt','-nro','FSTYPE,MAJ:MIN','-T',str(tmp)).decode().strip()
    assert disk==f'ext4 {os.major(dev)}:{os.minor(dev)}'=='ext4 259:2'
    exe=sha(p.read_bytes())
    assert exe=='055c513f07d570796f7538a5d7434148e56f8652f8562360d602da68b27ed07c'
    roster=cmd(str(p),'--list','--format','terse')
    assert sha(roster)=='149cfcf7a723475f7d42233c8dde0b29265964333856ba4bf3465a801ad0d17c'
    return dict(disk=disk,exe_sha256=exe,roster_sha256=sha(roster))
info=check()
before=(w/'attempts.jsonl').read_bytes()
entries=[json.loads(row)for row in before.splitlines()]
assert len(entries)==2
logs={}
for i in (1,0):
    old=entries[i]
    assert old['sha256']==info['exe_sha256']and old['argv'][1:]==['--exact','--nocapture','--test-threads=1']
    assert old['file']=='supplement-'+str(i)+'.log'and sha((w/old['file']).read_bytes())==old['output_sha256']
    assert check()==info
    start=time.monotonic_ns()
    dest=w/f'reverse-{i}.log'
    with dest.open('xb')as fd:
        run=subprocess.run([str(p),*old['argv']],cwd=work,env=env,stdout=fd,stderr=subprocess.STDOUT,timeout=560)
    elapsed=time.monotonic_ns()-start
    assert info==check() and run.returncode in (0,101)
    raw=dest.read_bytes()
    assert b'/home/'not in raw and b'/Users/'not in raw
    logs[str(i)]=dict(argv=old['argv'],exit=run.returncode,log=raw.decode(),log_sha256=sha(raw),elapsed_ns=elapsed)
    print('outcome',i,run.returncode,elapsed,sha(raw),flush=True)
assert (w/'attempts.jsonl').read_bytes()==before
packed=json.dumps(dict(**info,initial_sha256=sha(before),logs=logs)).encode()
print('seal',sha(packed),base64.b64encode(zlib.compress(packed,9)).decode())
