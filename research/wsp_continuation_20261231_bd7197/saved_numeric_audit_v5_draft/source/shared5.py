"""Frozen saved-data audit v5. No prior numeric certificate is assumed recovered."""
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sys

ROOT=Path(__file__).resolve().parents[1]
RECOVERY=ROOT.parent
SOURCE=ROOT/'source'
MODULE='tools.hcsn.posterior_nonnegative_validation_20261231_bd7197'
EXECUTION_ID='bd719729-saved-numeric-audit-v5-LOCAL-once'
ORIGINAL_FREEZE='e96353ebd4d1bfd0827a2dd044996b892b168192393637ba0f8b74d5b9d4491a'
SCIENCE_SECONDS=120.0
LEAF_SECONDS=117.0
OUTER_SECONDS=180.0

def utc():
    return datetime.now(timezone.utc).isoformat()

def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1<<20),b''):h.update(block)
    return h.hexdigest()

def read_json(path):
    return json.loads(Path(path).read_bytes())

def fsync_dir(path):
    fd=os.open(str(path),os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def durable_json(path,value,exclusive=False):
    path=Path(path)
    raw=(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    target=path if exclusive else path.with_name(path.name+'.pending')
    fd=os.open(str(target),os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,'wb',closefd=True) as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
    except BaseException:
        raise
    if not exclusive:os.replace(target,path)
    fsync_dir(path.parent)
    if path.read_bytes()!=raw:raise ValueError('Durable write readback mismatch')

def environment():
    return dict(python=platform.python_version(),python_full=sys.version,
        executable=sys.executable,numpy=importlib.metadata.version('numpy'),
        scipy_metadata_only=importlib.metadata.version('scipy'),
        machine=platform.machine(),byteorder=sys.byteorder,assertions_enabled=not bool(sys.flags.optimize))

def resource_admission():
    available=int(next(x.split()[1] for x in Path('/proc/meminfo').read_text().splitlines()
        if x.startswith('MemAvailable:')))*1024
    cpus=sorted(os.sched_getaffinity(0))
    if available<536870912 or not cpus:raise RuntimeError('LOCAL 512 MiB/one CPU admission unavailable')
    return dict(observed_utc=utc(),mem_available_bytes=available,minimum_available_bytes=536870912,
        selected_cpu=cpus[0],one_cpu_affinity_required=True,
        timeout_helper_as_limit=67108864,owner_as_limit=67108864,leaf_as_limit=402653184,
        three_process_address_space_upper_sum=536870912,
        enforced_by='Inherited RLIMIT_AS soft bound: helper64+owner64+leaf384 MiB; no leaf subprocesses')

def descriptor(path,role=None):
    path=Path(path)
    if path.is_symlink() or not path.is_file():raise ValueError('Regular bound file required')
    path=path.resolve()
    result=dict(path=str(path),bytes=path.stat().st_size,sha256=digest(path))
    if role:result['role']=role
    return result

def check_freeze(path,expected):
    if digest(path)!=expected:raise ValueError('V5 freeze changed')
    f=read_json(path)
    if f['execution_id']!=EXECUTION_ID or f['schema']!='hepta.saved-data-audit-freeze.bd7197.v5':
        raise ValueError('Wrong v5 identity')
    seen=set()
    for item in f['bound_files']:
        p=Path(item['path'])
        if str(p) in seen or item['bytes']<0:raise ValueError('Invalid bound inventory')
        seen.add(str(p))
        if p.is_symlink() or not p.is_file() or p.stat().st_size!=item['bytes'] or digest(p)!=item['sha256']:
            raise ValueError('Bound file changed: '+str(p))
    if environment()!=f['environment']:raise ValueError('Frozen environment changed')
    return f

def check_review(path,expected,freeze_sha):
    if digest(path)!=expected:raise ValueError('V5 source review changed')
    r=read_json(path)
    if not r.get('review_pass') or r.get('freeze_sha256')!=freeze_sha:
        raise ValueError('Independent source review does not admit v5 freeze')
    return r

def exact_fraction(value):
    return dict(numerator=hex(value.numerator),denominator=hex(value.denominator))
