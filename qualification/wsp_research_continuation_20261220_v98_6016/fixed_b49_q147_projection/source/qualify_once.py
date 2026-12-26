"""One bounded execution of the twelve frozen functional fixtures, when authorized."""
import resource
import signal
import time
import os
import sys
CPU,WALL=time.process_time(),time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(5,6))
resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE,(1024**2,1024**2))
resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
if os.getpriority(os.PRIO_PROCESS,0)<15: os.setpriority(os.PRIO_PROCESS,0,15)
os.umask(0o077)
signal.alarm(15)
import hashlib
import io
import json
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parent
assert sys.dont_write_bytecode and sys.pycache_prefix==str(ROOT/'UNUSED_PYCACHE')
assert not (ROOT/'UNUSED_PYCACHE').exists()
assert len(sys.argv)==3 and Path(sys.argv[1])==ROOT/'PROTOCOL.json'
raw=Path(sys.argv[1]).read_bytes()
assert len(raw)<=128*1024 and hashlib.sha256(raw).hexdigest()==sys.argv[2]
cfg=json.loads(raw)
assert cfg['source_root']==str(ROOT) and cfg['schema']=='fixed-B49-Q147-half-margin-projection-v98-v1'
for name,identity in cfg['sources'].items():
 p=ROOT/name
 assert not p.is_symlink() and p.stat().st_nlink==1
 b=p.read_bytes()
 assert len(b)==identity['bytes'] and hashlib.sha256(b).hexdigest()==identity['sha256']
b=Path(sys.executable).resolve().read_bytes()
assert len(b)==cfg['python']['bytes'] and hashlib.sha256(b).hexdigest()==cfg['python']['sha256']
OUT=ROOT/'actual_qualification_v1';OUT.mkdir(mode=0o700)
sys.path.insert(0,str(ROOT))
import qualify_projection_exact
import ray_exact
assert Path(qualify_projection_exact.__file__).resolve()==ROOT/'qualify_projection_exact.py'
assert Path(ray_exact.__file__).resolve()==ROOT/'ray_exact.py'
suite=unittest.defaultTestLoader.loadTestsFromTestCase(qualify_projection_exact.ProjectionCertificateTests)
names=[test.id().split('.')[-1] for test in suite]
assert names==cfg['qualification']['exact_test_names'] and len(names)==12
stream=io.StringIO()
result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
source_unchanged=all((ROOT/n).stat().st_size==i['bytes'] and hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==i['sha256'] for n,i in cfg['sources'].items())
completed=source_unchanged and result.wasSuccessful() and result.testsRun==12 and time.process_time()<5 and time.monotonic()-WALL<15
def save(name,raw):
 assert len(raw)<=1024**2
 with (OUT/name).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 assert (OUT/name).read_bytes()==raw
 return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
stdout=save('UNITTEST_OUTPUT.txt',stream.getvalue().encode())
report={'schema':'fixed-projection-twelve-functional-fixtures-result-v98-v1','completed':completed,
 'tests_run':result.testsRun,'errors':len(result.errors),'failures':len(result.failures),
 'test_names':names,'original_stdout':stdout,'CPU_seconds':time.process_time()-CPU,
 'whole_process_CPU_seconds':time.process_time(),'wall_seconds':time.monotonic()-WALL,
 'source_bytes_after_equal':source_unchanged,'private_data_reads':0,'Actor_or_PMF_or_BLAS_or_solver_or_native_calls':0,
 'new_scientific_candidate_creation':0,'protocol_sha256':sys.argv[2]}
save('RESULT.json',(json.dumps(report,sort_keys=True,indent=2)+'\n').encode())
late=time.process_time()>=5 or time.monotonic()-WALL>=15
if late: save('LATE_COMPLETION_FAILURE.json',b'{"completed":false,"reason":"final receipt exceeded budget"}\n')
signal.alarm(0)
print(json.dumps(dict(report,completed=completed and not late),sort_keys=True),flush=True)
raise SystemExit(0 if completed and not late else 2)
