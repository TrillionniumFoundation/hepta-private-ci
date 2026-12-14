"""ROG isolated three-request native execution; no compilation, fitting or retry."""
if not __debug__:
    raise RuntimeError('Assertions are required; optimized Python is not supported.')

import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import zlib

os.umask(0o077)
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
resource.setrlimit(resource.RLIMIT_CPU,(2,3))
resource.setrlimit(resource.RLIMIT_AS,(4*1024**3,4*1024**3))
root = Path('/home/qian-qi/work/hepta-v2-prospective-764c-20261204-v1')
root.mkdir(exist_ok=False)
sha = lambda raw:hashlib.sha256(raw).hexdigest()
payload_raw = zlib.decompress(base64.b64decode(sys.stdin.read(),validate=True))
payload = json.loads(payload_raw)
plan_raw = payload['plan_json'].encode();plan = json.loads(plan_raw);plan_sha = sha(plan_raw)
assert plan_sha == payload['plan_sha256']
assert sha(Path(__file__).read_bytes()) == plan['input_files']['native_run.py']['sha256']
binary = Path(plan['native_binary_path'])
assert sha(binary.read_bytes()) == plan['native_binary_sha256']
models = {name:raw.encode() for name,raw in payload['models'].items()}
assert set(models) == set(plan['models'])
for name,raw in models.items():
    assert sha(raw) == plan['models'][name]
    (root/(name+'.json')).write_bytes(raw)
assert len(payload['worlds']) == 2
for world in payload['worlds']:
    assert sha(world['public_json'].encode()) == world['expected_public_sha256']
(root/'PLAN.json').write_bytes(plan_raw)
environment = dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',
    NUMEXPR_NUM_THREADS='1',BLIS_NUM_THREADS='1',VECLIB_MAXIMUM_THREADS='1')


def child_limit():
    resource.setrlimit(resource.RLIMIT_CPU,(2,3))


runs = [];failed = False
for name in ('belief_only','joint','v2'):
    request = {'original_json':models['original'].decode(),'expected_original_sha256':plan['models']['original'],
        'candidate_json':models[name].decode(),'expected_candidate_sha256':plan['models'][name],
        'worlds':payload['worlds']}
    raw = json.dumps(request,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    assert len(raw) <= 3*1024*1024
    (root/(name+'.request.json')).write_bytes(raw)
    start = time.perf_counter();prior = resource.getrusage(resource.RUSAGE_CHILDREN)
    process = subprocess.Popen([str(binary)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
        env=environment,start_new_session=True,preexec_fn=child_limit)
    timeout = False
    try:out,err = process.communicate(raw,timeout=8)
    except subprocess.TimeoutExpired:
        timeout = True;os.killpg(process.pid,signal.SIGKILL);out,err = process.communicate()
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    packed = gzip.compress(out,compresslevel=1,mtime=0)
    (root/(name+'.response.json.gz')).write_bytes(packed);(root/(name+'.stderr')).write_bytes(err)
    record = {'candidate':name,'exit_code':process.returncode,'timeout':timeout,
        'request_sha256':sha(raw),'response_sha256':sha(out),'response_gzip_sha256':sha(packed),
        'response_bytes':len(out),'wall_seconds':time.perf_counter()-start,
        'child_cpu_seconds':after.ru_utime+after.ru_stime-prior.ru_utime-prior.ru_stime}
    runs.append(record)
    if process.returncode == 0:
        result = json.loads(out)
        assert result['candidate_sha256'] == plan['models'][name]
        assert result['request_sha256'] == sha(raw)
    else:failed = True
    (root/'RUN_PROGRESS.json').write_text(json.dumps(runs,sort_keys=True,indent=2)+'\n')
assert sha(binary.read_bytes()) == plan['native_binary_sha256']
assert all(sha((root/(name+'.json')).read_bytes()) == digest for name,digest in plan['models'].items())
self_usage = resource.getrusage(resource.RUSAGE_SELF);children = resource.getrusage(resource.RUSAGE_CHILDREN)
receipt = {'schema':'hepta.prospective-native-execution.v1','status':'INCOMPLETE' if failed else 'COMPLETE',
    'plan_sha256':plan_sha,'payload_sha256':sha(payload_raw),'binary_sha256':plan['native_binary_sha256'],
    'affinity':sorted(os.sched_getaffinity(0)),'runs':runs,'native_process_invocations':len(runs),
    'parent_cpu_seconds_before_final_receipt':self_usage.ru_utime+self_usage.ru_stime,
    'children_cpu_seconds':children.ru_utime+children.ru_stime,
    'aggregate_hard_cpu_bound_seconds':12,'new_training_steps':0,'new_solver_calls':0,
    'source_models_unchanged':True,'production_adoption':False}
(root/'EXECUTION.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
print(json.dumps(receipt,sort_keys=True))
