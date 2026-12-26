from __future__ import annotations
import datetime, hashlib, json, os, resource, shutil, signal, subprocess, sys, time
from pathlib import Path
B=Path(__file__).resolve().parent
OUT=Path('/tmp/wsp25_weightcode_scan_run_7b12')
freeze=json.loads((B/'SOURCE_FREEZE.json').read_text())
for e in freeze['files']:
    p=Path(e['absolute_path']);z=p.read_bytes()
    assert len(z)==e['size'] and hashlib.sha256(z).hexdigest()==e['sha256'],e['relative_path']
assert shutil.disk_usage('/tmp').free>=512*1024**2
assert shutil.disk_usage(B).free>=64*1024**2
with (B/'RUN_INTENT.json').open('x') as f:
    json.dump({'utc':datetime.datetime.now(datetime.UTC).isoformat(),'id':'wsp25-weightcode-scan-v1'},f);f.flush();os.fsync(f.fileno())
OUT.mkdir(mode=0o700)
env=os.environ.copy();env.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
def limits():
    resource.setrlimit(resource.RLIMIT_CPU,(420,430))
    resource.setrlimit(resource.RLIMIT_AS,(3*1024**3,3*1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(512*1024**2,512*1024**2))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
before=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.monotonic();timedout=False
with (OUT/'stdout.txt').open('xb') as stdout,(OUT/'stderr.txt').open('xb') as stderr:
    p=subprocess.Popen([sys.executable,'-u',str(B/'driver.py')],cwd=OUT,env=env,preexec_fn=limits,
                       start_new_session=True,stdout=stdout,stderr=stderr)
    try: code=p.wait(timeout=600)
    except subprocess.TimeoutExpired:
        timedout=True;os.killpg(p.pid,signal.SIGKILL);code=p.wait(timeout=10)
after=resource.getrusage(resource.RUSAGE_CHILDREN)
r={'returncode':code,'timed_out':timedout,'wall_seconds':time.monotonic()-start,
   'child_tree_cpu_seconds':after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
   'peak_rss_kib':after.ru_maxrss,'utc':datetime.datetime.now(datetime.UTC).isoformat(),
   'outer_timeout_does_not_assert_termination_of_detached_program_session':True}
with (OUT/'RUN_RESULT.json').open('x') as f:json.dump(r,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
print(json.dumps(r),flush=True)
