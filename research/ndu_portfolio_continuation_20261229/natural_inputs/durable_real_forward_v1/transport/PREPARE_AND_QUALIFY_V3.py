"""Standard-library supervision checks only; never import a model or run science."""
import ast
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

BASE = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
ROOT = BASE/'execution/durable_real_forward_transport_v3'
SUPERVISOR = BASE/'durable_real_forward_candidate_v1/RUN_ROG_V3.py'
SUPERVISOR_SHA = 'fc90951f5fb60b9c5e331effa8b3c906cc4bf03d26039180e598baa119919dec'
PROFILE = Path('/home/qian-qi/.hepta-kaggle-adoption-releases/v23-readiness-diagnostics-29c21622-v2/colab_private_cpu600.py')
PROFILE_SHA = '1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9'


def identity(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def write_json(path, value):
    with path.open('x') as handle:
        json.dump(value,handle,sort_keys=True,indent=2,allow_nan=False)
        handle.write('\n')
    return identity(path)


os.umask(0o077)
began = time.monotonic()
if identity(SUPERVISOR)['sha256'] != SUPERVISOR_SHA or identity(PROFILE)['sha256'] != PROFILE_SHA:
    raise ValueError('frozen supervision or provider source changed')
ast.parse(SUPERVISOR.read_bytes())
ROOT.mkdir(parents=True,exist_ok=False)
affinity = sorted(os.sched_getaffinity(0))
if len(affinity) < 2:
    raise RuntimeError('two CPU fixture profile unavailable')
os.sched_setaffinity(0,set(affinity[:2]))
spec = importlib.util.spec_from_file_location('durable_supervision_only',SUPERVISOR)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
cgroup = module.cgroup_snapshot()
quota,period = cgroup['fields']['cpu.max'].split()
if cgroup['fields']['memory.max'] != '2147483648' or quota == 'max' or int(quota) != 2*int(period):
    raise RuntimeError('actual fixture cgroup is not the stated two CPU/2GiB profile')
copies = {}
for name, expected in (
    ('RESOURCE_PROFILE_SOURCE_EVIDENCE.json','bde2d67d6498282db624ca971068c538b5cd9d853d22cb8d29db08a9f4f670cb'),
    ('RESOURCE_COMPATIBILITY_REVIEW.json','b66af130f38851570e47890b24bbfe180db52f4045fbc88f605d568f7389b2c0')):
    source = BASE/'execution/video_v2_causal_transport_v1'/name
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('routing source identity')
    with (ROOT/name).open('xb') as handle:
        handle.write(raw)
    copies[name] = identity(ROOT/name)
routing = dict(schema='hepta.durable-real-resource-route.v1',selected_execution_host='rog',
    required_profile=dict(cpu_affinity_count=2,torch_threads=2,interop_threads=1,
        scientific_process_tree_seconds=120,per_process_as_bytes=2147483648,
        process_tree_memory_max_bytes=2147483648),
    installed_private_colab_profile='private-cpu-process-600-as16g-v1',
    installed_private_colab_affinity_count=1,known_private_colab_profile_compatible=False,
    other_matching_profiles_verified=False,
    reason='The verified installed private-input Colab profile permits one CPU; frozen science requires two. Use authorized ROG without altering provider limits.',
    installed_source_reverified_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    installed_source=dict(path=str(PROFILE),**identity(PROFILE)),
    source_evidence=copies,
    historical_readiness_utc='2026-12-29T13:28:14.654548+00:00',
    historical_readiness_sha256='286b3652d17b9a4722f46a1eee6ccab577015b7868ea880904539a3a458fb803',
    historical_readiness_is_not_current_availability=True,
    previous_sunfo_request='ndu-ca8ebade3ce1-durable-20261229-v1',
    previous_sunfo_release='unconfirmed; no reuse of that owned lease',
    cloud_model_calls_for_this_science=0,provider_profiles_modified=False,
    prior_preparation=dict(job_id='1a2c22c1587-49c7-16e3a',
        authoritative_state='unresolved: launch_unknown; status/read reported job directory absent',
        same_science_launched=False,
        original_target_exists=(BASE/'execution/durable_real_forward_transport_v1').exists()))
route_identity = write_json(ROOT/'ROUTING_DECISION.json',routing)

writer = """import json,os,time,sys
from pathlib import Path
p=Path(sys.argv[1])
(p/'READY.json').write_text(json.dumps(dict(pid=os.getpid(),pgid=os.getpgrp(),sid=os.getsid(0))))
with (p/'writer.log').open('xb',buffering=0) as h:
 for _ in range(200):
  h.write(b'x'*4096)
  time.sleep(0.02)
"""
leader = """import os,subprocess,sys,time
from pathlib import Path
p=Path(sys.argv[1])
subprocess.Popen([sys.executable,'-I','-S','-c',sys.argv[2],str(p)])
deadline=time.monotonic()+2
while not (p/'READY.json').exists():
 if time.monotonic()>deadline: raise RuntimeError('writer did not start')
 time.sleep(0.005)
if sys.argv[3]=='early_exit': os._exit(17)
time.sleep(5)
"""
cases=[]
for mode in ('early_exit','timeout'):
    path=ROOT/mode
    path.mkdir(mode=0o700)
    process=None
    cleanup=None
    timed_out=False
    start=time.monotonic()
    try:
        with (path/'leader.stdout.log').open('xb') as out, (path/'leader.stderr.log').open('xb') as err:
            process=subprocess.Popen([sys.executable,'-I','-S','-c',leader,str(path),writer,mode],
                stdout=out,stderr=err,start_new_session=True)
            try:
                initial_code=process.wait(timeout=4 if mode=='early_exit' else 0.15)
            except subprocess.TimeoutExpired:
                timed_out=True
                initial_code=None
    finally:
        if process is not None:
            cleanup=module.stop_owned_group(process,cgroup['path'])
    ready=json.loads((path/'READY.json').read_bytes())
    first=identity(path/'writer.log')
    time.sleep(0.05)
    second=identity(path/'writer.log')
    checks=dict(own_writer_was_live_before_cleanup=ready['pid'] in cleanup['live_before'],
        one_inherited_session=ready['pgid']==ready['sid']==process.pid,
        group_empty_after_cleanup=cleanup['live_after']==[],
        file_identity_stable_after_cleanup=first==second,
        declared_outcome=initial_code==17 if mode=='early_exit' else timed_out,
        bounded_cleanup=time.monotonic()-start<7)
    row=dict(mode=mode,passed=all(checks.values()),checks=checks,
        initial_leader_exit_code=initial_code,timed_out=timed_out,cleanup=cleanup,
        writer_identity=first,seconds=time.monotonic()-start)
    write_json(path/'CASE_RECEIPT.json',row)
    cases.append(row)
report=dict(schema='hepta.durable-supervisor-stdlib-qualification.v3',
    passed=all(row['passed'] for row in cases),cases=cases,
    exact_supervisor=dict(path=str(SUPERVISOR),**identity(SUPERVISOR)),
    source_unchanged=identity(SUPERVISOR)['sha256']==SUPERVISOR_SHA,
    cgroup_before=cgroup,cgroup_after=module.cgroup_snapshot(),
    cpu_affinity=sorted(os.sched_getaffinity(0)),wall_seconds=time.monotonic()-began,
    torch_imported=False,actual_neural_calls=0,scientific_launches=0,
    scope='Two real OS supervision fixtures using only standard-library writer processes',
    routing=dict(path=str(ROOT/'ROUTING_DECISION.json'),**route_identity))
report_id=write_json(ROOT/'SUPERVISION_QUALIFICATION.json',report)
print(json.dumps(dict(passed=report['passed'],source_unchanged=report['source_unchanged'],
    cases=cases,report=report_id,routing=route_identity,path=str(ROOT),scientific_launches=0)),flush=True)
raise SystemExit(0 if report['passed'] and report['source_unchanged'] else 1)
