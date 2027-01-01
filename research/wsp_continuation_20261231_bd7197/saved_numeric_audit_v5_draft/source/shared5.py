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
        if str(p.resolve())!=str(p) or p.is_symlink() or not p.is_file() or p.stat().st_size!=item['bytes'] or digest(p)!=item['sha256']:
            raise ValueError('Bound file changed: '+str(p))
    require_bound_consumer_paths(f)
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

def full_panel_explicit_rng_activity():
    """Derived from the unchanged successful full verifier, not a raw-bit trace."""
    histories,event_updates,families,pairs,bootstraps=1536,122880,6,128,2000
    return dict(count_scope='Explicit successful verifier API calls and returned values; excludes library initialization and OS entropy',
        generator_constructor_calls=histories+families,pcg64_constructor_calls=histories+families,
        method_calls=dict(random=2*histories,uniform=histories,integers=families),
        total_method_calls=3*histories+families,
        reconstructed_floating_values=33*event_updates,
        bootstrap_integer_values=families*bootstraps*pairs,
        original_report_metadata_uuid4_calls=1,
        raw_bit_generator_word_draws=None,raw_bit_generator_word_draws_status='NOT_INSTRUMENTED',
        rng_calls_zero_claimed=False)

PANEL_CONSUMED_FILES=(
    'RESULTS.json','EPISODES.jsonl.gz','SOURCE_FREEZE.json',
    'COLD_RESULT.json','COLD_EXPECTED.json','COLD_INPUTS.npy',
    'inputs/ADMISSION.json','inputs/fields/POSTERIOR_FIELDS.npz',
    'inputs/fields/HCSN_FIELDS.npz','inputs/fields/EWMA_FIELDS.npz',
    'inputs/evidence/HCSN_QUALIFICATION.json','inputs/evidence/EWMA_QUALIFICATION.json',
    'inputs/evidence/INDEPENDENT_RECOVERY_REVIEW.json')
ADAPTER_CONSUMED_FILES=(
    'shared5.py','stage_owner.py','audit_owner.py','audit_worker.py','dyadic_readout.py',
    'extract_rules5.py','prepare5.py','original_verify_rules.py','RULE_DERIVATION.json',
    'STAGE_PRIMITIVE_DERIVATION.json','DYADIC_PROVENANCE.json','PROTOCOL_ZH.md')

def consumer_paths(original_source_root,panel_root,adapter_root):
    original_source_root=Path(original_source_root).resolve()
    panel_root=Path(panel_root).resolve();adapter_root=Path(adapter_root).resolve()
    here=original_source_root/'tools/hcsn/posterior_nonnegative_validation_20261231_bd7197'
    source_freeze=here/'SOURCE_FREEZE.json'
    if digest(source_freeze)!=ORIGINAL_FREEZE:raise ValueError('Original parent source freeze changed')
    mapping=read_json(source_freeze)['source_sha256']
    if len(mapping)!=30:raise ValueError('Exactly 30 original declared sources required')
    result=[source_freeze]
    for name in ('tools/__init__.py','tools/hcsn/__init__.py'):
        p=original_source_root/name
        if p.exists():result.append(p)
    for name in sorted(mapping):
        relative=Path(name)
        if relative.is_absolute() or '..' in relative.parts:raise ValueError('Source path escape')
        result.append(original_source_root/relative)
    result.extend(panel_root/name for name in PANEL_CONSUMED_FILES)
    result.extend(adapter_root/name for name in ADAPTER_CONSUMED_FILES)
    result.extend((ROOT/'PRIOR_OBSERVATIONS.json',ROOT/'RESOURCE_DISCOVERY.public.json'))
    return sorted({str(p.resolve()) for p in result})

def require_bound_consumer_paths(f):
    declared=f['bound_files']
    bound={item['path']:item for item in declared}
    if len(bound)!=len(declared):raise ValueError('Duplicate frozen path')
    required=consumer_paths(f['original_source_root'],f['panel_root'],f['adapter_root'])
    if required!=f['required_consumer_paths']:raise ValueError('Frozen consumer closure changed')
    missing=set(required)-set(bound)
    if missing:raise ValueError('Unbound actual consumer input: '+','.join(sorted(missing)))
    if Path(f['adapter_root']).resolve()!=SOURCE:raise ValueError('Unexpected live adapter parent')
    for base in (Path(f['original_source_root']),Path(f['adapter_root'])):
        if next(base.rglob('*.pyc'),None) is not None:raise ValueError('Unbound task bytecode cache found')
    for path in required:
        p=Path(path)
        if str(p.resolve())!=path or p.is_symlink() or not p.is_file():
            raise ValueError('Consumer path identity changed: '+path)
    return required

def install_task_input_guard(f,output,metadata_paths=(),artifact_path=None):
    """Python open-event guard for task inputs; not a system-call-wide sandbox."""
    require_bound_consumer_paths(f)
    bound={str(Path(item['path']).resolve()) for item in f['bound_files']}
    metadata={str(Path(p).resolve()) for p in metadata_paths}
    output=Path(output).resolve()
    artifact=Path(artifact_path).resolve() if artifact_path is not None else None
    roots=tuple(Path(p).resolve() for p in f['task_read_roots'])
    state=dict(scope='Python open events within frozen task roots; interpreter/library/OS inputs are outside this task-file trace',
        bound_task_file_open_calls=0,validated_metadata_file_open_calls=0,
        unbound_task_file_read_attempts=0,immutable_task_file_write_attempts=0,
        inherited_integer_file_descriptors_not_reclassified=True)
    write_mask=os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND
    def hook(event,args):
        if event!='open':return
        raw,mode,flags=args
        if isinstance(raw,int):return
        if not isinstance(raw,(str,bytes,os.PathLike)):raise ValueError('Unknown open path type')
        lexical=Path(os.fsdecode(raw))
        if not lexical.is_absolute():lexical=Path.cwd()/lexical
        actual=lexical.resolve()
        if actual.is_relative_to(output) or (artifact is not None and actual==artifact):return
        in_scope=any(lexical.is_relative_to(root) or actual.is_relative_to(root) for root in roots)
        if not in_scope:return
        writes=bool(flags & write_mask)
        if actual.is_dir() and not writes:return
        key=str(actual)
        if writes:
            state['immutable_task_file_write_attempts']+=1
            raise PermissionError('Frozen task input write refused: '+str(lexical))
        if key in bound:
            state['bound_task_file_open_calls']+=1
            return
        if key in metadata:
            state['validated_metadata_file_open_calls']+=1
            return
        state['unbound_task_file_read_attempts']+=1
        raise PermissionError('Unbound task input read refused: '+str(lexical))
    sys.addaudithook(hook)
    return state
