from __future__ import annotations
import datetime, hashlib, json, os, resource, shutil, subprocess, sys, time
from pathlib import Path

base=Path(__file__).resolve().parent
freeze=json.loads((base/'SOURCE_FREEZE.json').read_text())
for r in freeze['files']:
    assert hashlib.sha256((base/r['path']).read_bytes()).hexdigest()==r['sha256'],r['path']
assert shutil.disk_usage(base).free>=64*1024*1024,'scratch minimum64MiB'
with (base/'RUN_INTENT.json').open('x') as f:
    json.dump({'id':'wsp25-alter-official-minimal-v1','utc':datetime.datetime.now(datetime.UTC).isoformat()},f)
    f.flush();os.fsync(f.fileno())
def limit():
    resource.setrlimit(resource.RLIMIT_CPU,(10,12))
    resource.setrlimit(resource.RLIMIT_AS,(512*1024*1024,512*1024*1024))
env=os.environ.copy()
env.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
before=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.monotonic()
try:
    p=subprocess.run([sys.executable,str(base/'driver.py')],cwd=base,env=env,preexec_fn=limit,timeout=15,capture_output=True)
    rc=p.returncode;stdout=p.stdout;stderr=p.stderr;timedout=False
except subprocess.TimeoutExpired as e:
    rc=None;stdout=e.stdout or b'';stderr=e.stderr or b'';timedout=True
after=resource.getrusage(resource.RUSAGE_CHILDREN)
meta={'returncode':rc,'timeout':timedout,'wall_seconds':time.monotonic()-start,
      'child_cpu_seconds':after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
      'peak_rss_kib':after.ru_maxrss,'completed_utc':datetime.datetime.now(datetime.UTC).isoformat()}
for name,data in [('stdout.json',stdout),('stderr.txt',stderr),('RUN_RESULT.json',(json.dumps(meta,indent=2)+'\n').encode())]:
    with (base/name).open('xb') as f: f.write(data);f.flush();os.fsync(f.fileno())
print(json.dumps(meta))
