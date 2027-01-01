import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import time
import tarfile

ROOT=Path('/workspace/scratch/222d543d0b06')
ATTEMPT=ROOT/'t8-primary-attempt-1'
OUTER=ROOT/'t8-primary-execution-1'
SOURCE=ROOT/'t8-recovery/source'
OUT=ROOT/'t8-primary-delivery-1'
OUT.mkdir(exist_ok=False)
started_unix=time.time()
began_wall=time.perf_counter()
began_cpu=time.process_time()
def sha(data):return hashlib.sha256(data).hexdigest()
def encoded(value):return (json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def save(path,value):
    with path.open('xb') as stream:
        stream.write(encoded(value));stream.flush();os.fsync(stream.fileno())
execution_bytes=(ATTEMPT/'EXECUTION.json').read_bytes()
outer_bytes=(OUTER/'EXECUTION.json').read_bytes()
execution=json.loads(execution_bytes)
outer=json.loads(outer_bytes)
assert execution['successful_child'] is True and execution['changed_sources_after_execution']==[]
assert outer['exit_code']==0 and outer['retry'] is False and outer['scientific_attempts']==1
assert execution['freeze_commit_supplied_by_root']==outer['freeze_commit']=='60366fd8c451991e185c54c8b2bdc4eb9c125439'
plan={'schema':'hepta.cell.T8.local-packaging-plan.v1','scientific_attempts_started_by_packager':0,
      'freeze_commit':outer['freeze_commit'],'execution_sha256':sha(execution_bytes),
      'outer_execution_sha256':sha(outer_bytes),'started_unix':started_unix,
      'scope':'Copy already completed original attempt, exact frozen sources and outer records; no source/result edits or reruns.'}
save(OUT/'PACKAGING_PLAN.json',plan)
members={}
def add(name,data):
    assert name not in members and not name.startswith('/') and '..' not in Path(name).parts
    assert len(data)<=33554432
    members[name]=data
for path in sorted(ATTEMPT.rglob('*')):
    if path.is_file():
        assert not path.is_symlink()
        add(path.relative_to(ATTEMPT).as_posix(),path.read_bytes())
lock_bytes=(SOURCE/'t8/SOURCE_LOCK.json').read_bytes()
assert sha(lock_bytes)=='04d99f3b5edf6d5a0b599ecf179c6f3e8fd0d358bb8b84e0d1c540d3a8f3deb2'
lock=json.loads(lock_bytes)
for relative,digest in lock['files'].items():
    path=(SOURCE/'t8'/relative).resolve()
    assert path.is_relative_to(SOURCE.resolve()) and not path.is_symlink()
    data=path.read_bytes()
    assert sha(data)==digest
    add(path.relative_to(SOURCE.resolve()).as_posix(),data)
add('t8/SOURCE_LOCK.json',lock_bytes)
for path in sorted(OUTER.iterdir()):
    if path.is_file():add('outer/'+path.name,path.read_bytes())
add('outer/run_t8_primary_once.py',(ROOT/'run_t8_primary_once.py').read_bytes())
add('packaging/PACKAGING_PLAN.json',(OUT/'PACKAGING_PLAN.json').read_bytes())
add('packaging/package_t8_primary_once.py',Path(__file__).read_bytes())
assert len(members)<96 and sum(map(len,members.values()))<=134217728
manifest={name:{'bytes':len(data),'sha256':sha(data)} for name,data in sorted(members.items())}
add('OUTPUT_MANIFEST.json',encoded(manifest))
artifact=OUT/'t8_primary_raw_results.tar.gz'
with artifact.open('xb') as raw:
    with gzip.GzipFile(filename='',fileobj=raw,mode='wb',mtime=0,compresslevel=6) as zipped:
        with tarfile.open(fileobj=zipped,mode='w') as archive:
            for name,data in sorted(members.items()):
                info=tarfile.TarInfo(name);info.size=len(data);info.mode=0o644
                info.uid=info.gid=info.mtime=0;info.uname=info.gname=''
                archive.addfile(info,io.BytesIO(data))
    raw.flush();os.fsync(raw.fileno())
artifact_bytes=artifact.read_bytes()
artifact_sha=sha(artifact_bytes)
finished_unix=time.time()
finalization={'schema':'hepta.cell.T8.local-artifact-finalization.v1',
    'execution_sha256':sha(execution_bytes),'outer_execution_sha256':sha(outer_bytes),
    'artifact_bytes':len(artifact_bytes),'artifact_sha256':artifact_sha,
    'packaging_cpu_seconds':time.process_time()-began_cpu,
    'packaging_wall_seconds':time.perf_counter()-began_wall,
    'packaging_started_unix':started_unix,'packaging_finished_unix':finished_unix,
    'post_execution_to_packaging_start_wall_seconds':started_unix-execution['finished_unix'],
    'regular_members':len(members),'decoded_bytes':sum(map(len,members.values())),
    'scope':'Separate packaging-process measured window: read original completed files/sources, generate manifest, gzip tar, fsync archive and compute final archive SHA. Finalization/binding writes and remote publication follow this prefix. The post-execution human-review interval is recorded separately and is not algorithm training time.',
    'new_worlds':0,'fit_runs':0,'native_calls':0,'original_attempt_modified':False}
save(OUT/'FINALIZATION.json',finalization)
def bound(path):
    data=path.read_bytes();return {'path':str(path),'bytes':len(data),'sha256':sha(data)}
binding={'schema':'hepta.cell.T8.independent-review.attempt-binding.v1',
    'attempt_id':'222d-T8-primary-1','freeze_commit':outer['freeze_commit'],
    'execution_mode':'local-bounded','scientific_attempts':1,
    'study_source_lock':{'bytes':len(lock_bytes),'sha256':sha(lock_bytes)},
    'artifact':{'bytes':len(artifact_bytes),'sha256':artifact_sha},
    'records':{'finalization':bound(OUT/'FINALIZATION.json'),'outer_execution':bound(OUTER/'EXECUTION.json')}}
save(OUT/'ATTEMPT_BINDING.json',binding)
print(json.dumps({'artifact':str(artifact),'artifact_bytes':len(artifact_bytes),'artifact_sha256':artifact_sha,
                  'members':len(members),'binding':bound(OUT/'ATTEMPT_BINDING.json'),
                  'finalization':finalization},sort_keys=True))
