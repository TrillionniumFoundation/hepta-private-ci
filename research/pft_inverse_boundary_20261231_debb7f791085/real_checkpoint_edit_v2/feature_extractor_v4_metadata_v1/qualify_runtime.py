"""Actual installed-version freeze plus isolated v4 metadata preflight; no model."""
import os, resource, signal, time
START, CPU = time.monotonic(), time.process_time()
resource.setrlimit(resource.RLIMIT_AS, (512*1024**2, 512*1024**2))
resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2, 1024**2))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
os.umask(0o077)
signal.alarm(60)
import hashlib, importlib.metadata, importlib.util, json, re, stat, subprocess, sys
from pathlib import Path
ROOT = Path('/tmp/hepta-pft-r3-debb7f791085-20261231')
STAGE = ROOT/'staging-v4-metadata-v1'
OUTPUT = ROOT/'output/validate-v4-metadata-v1'
SOURCE_SHA256 = '89bd10fda697a37b046c3345b9e2fa1ac7afc94bae3feceec674a26eab2b8077'
OLD_PLAN_SHA256 = '2cc20f557a3737a441819345e718340857ec00f4e45bc980b85e42886ab9f654'
PINS = {'admit_extract.py':'e7c66c5910c9d4ef867343d048862d66cba94c6dc3a4e29b2e1d1effd3749384',
        'verify_admission.py':'51d226be75c4caae3942d1b5be8a2d759eaf232c2485c6713daf73997f327736'}
def canonical(value): return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(raw): return hashlib.sha256(raw).hexdigest()
def read(path, expected):
    if path.resolve(strict=True) != path: raise ValueError('SYMLINK_PATH')
    fd=os.open(path,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW|os.O_CLOEXEC)
    with os.fdopen(fd,'rb') as stream:
        before=os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size>1024**2: raise ValueError('INPUT_BOUND')
        raw=stream.read(1024**2+1);after=os.fstat(stream.fileno())
    identity=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if identity(before)!=identity(after) or identity(path.stat())!=identity(before) or sha(raw)!=expected: raise ValueError('INPUT_IDENTITY')
    return raw
def write(path, raw):
    with path.open('xb') as stream:
        if stream.write(raw)!=len(raw): raise OSError('SHORT_WRITE')
if sys.prefix != str(ROOT/'runtime'): raise ValueError('WRONG_RUNTIME_PREFIX')
source=read(ROOT/'extract_features_v4_metadata_source.py',SOURCE_SHA256)
old_plan_raw=read(ROOT/'staging/extraction_plan.private.json',OLD_PLAN_SHA256)
plan=json.loads(old_plan_raw)
STAGE.mkdir(mode=0o700,exist_ok=False)
write(STAGE/'extract_features.py',source)
for filename,expected in PINS.items(): write(STAGE/filename,read(ROOT/'staging'/filename,expected))
spec=importlib.util.spec_from_file_location('actual_v4_metadata_verifier',STAGE/'extract_features.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
packages={}
for distribution in importlib.metadata.distributions():
    name=re.sub(r'[-_.]+','-',distribution.metadata['Name']).lower()
    if name in packages: raise ValueError('DUPLICATE_DISTRIBUTION')
    packages[name]=distribution.version
packages=dict(sorted(packages.items()))
frozen={'python':'.'.join(map(str,sys.version_info[:3])),'packages':packages}
execution=plan['execution']
execution.update(expected_package_versions=packages,expected_python_version=frozen['python'],
    expected_runtime_versions_sha256=sha(canonical(frozen)),extractor_sha256=SOURCE_SHA256,
    admission_receipt_id='pft-r2-scorer49-debb7f791085-20261231-extract-v4-metadata-v1')
contract=execution['admission_contract']
contract['wrapper_path']=str(STAGE/'admit_extract.py')
contract['receipt_path']=str(ROOT/'admission/extract-v4-metadata-v1.private.json')
if Path(contract['receipt_path']).exists(): raise ValueError('NEW_ADMISSION_ID_ALREADY_EXISTS')
verified=module.verify_runtime_versions(execution)
if 'numpy' in sys.modules or 'torch' in sys.modules: raise ValueError('NUMERICAL_IMPORT_DURING_METADATA')
plan_raw=canonical(plan)+b'\n';plan_sha=sha(plan_raw)
write(STAGE/'extraction_plan.private.json',plan_raw)
write(STAGE/'runtime_versions.private.json',canonical(verified)+b'\n')
guard="""import json,runpy,sys
program=sys.argv[1];sys.argv=sys.argv[1:];status=0
try:runpy.run_path(program,run_name='__main__')
except SystemExit as error:status=error.code
print(json.dumps({'guard':'stdlib after actual v4 main','exit_code':status,'numpy_imported':'numpy' in sys.modules,'torch_imported':'torch' in sys.modules},sort_keys=True))
raise SystemExit(status)
"""
command=[sys.executable,'-I','-B','-c',guard,str(STAGE/'extract_features.py'),'--plan',str(STAGE/'extraction_plan.private.json'),'--output',str(OUTPUT),'--validate-only']
children_before=resource.getrusage(resource.RUSAGE_CHILDREN)
child=subprocess.run(command,capture_output=True,timeout=40,check=False)
children_after=resource.getrusage(resource.RUSAGE_CHILDREN)
write(STAGE/'preflight.stdout',child.stdout);write(STAGE/'preflight.stderr',child.stderr)
if child.returncode!=0: raise ValueError('V4_PREFLIGHT_NONZERO:'+str(child.returncode))
observed_guard=json.loads(child.stdout)
if observed_guard['numpy_imported'] or observed_guard['torch_imported']: raise ValueError('CHILD_NUMERICAL_IMPORT')
terminal_raw=(OUTPUT/'terminal.private.json').read_bytes();terminal=json.loads(terminal_raw)
if terminal['status']!='METADATA_VALIDATED_MODEL_NOT_EXECUTED': raise ValueError('TERMINAL_STATUS')
if terminal['plan_sha256']!=plan_sha or terminal['extractor_sha256']!=SOURCE_SHA256: raise ValueError('TERMINAL_BINDING')
counts={key:terminal[key] for values in module.CALL_COUNTERS.values() for key in values}
if any(value!=0 for value in counts.values()) or terminal['torch_imported']: raise ValueError('UNEXPECTED_SCIENTIFIC_EXECUTION')
if module.verify_runtime_versions(execution)!=verified: raise ValueError('RUNTIME_CHANGED')
result={'schema':'pft.actual-v4-runtime-metadata-qualification.v1',
    'status':'ACTUAL_VERSION_SET_AND_METADATA_PREFLIGHT_PASSED_MODEL_NOT_EXECUTED',
    'qualifier_sha256':sha(Path(__file__).read_bytes()),'v4_source_sha256':SOURCE_SHA256,'old_v3_plan_sha256':OLD_PLAN_SHA256,
    'new_v4_plan_sha256':plan_sha,'runtime_versions':verified,'runtime_python_executable':sys.executable,
    'runtime_prefix':sys.prefix,'admission_receipt_id':execution['admission_receipt_id'],
    'new_receipt_path':contract['receipt_path'],'new_admission_created':False,'live_scientific_admission_exercised':False,
    'preflight_terminal_sha256':sha(terminal_raw),'preflight_terminal_status':terminal['status'],
    'preflight_counter_values':counts,'child_guard':observed_guard,'full_base_payload_verified':terminal['full_base_payload_verified'],
    'numpy_imported_in_qualifier':'numpy' in sys.modules,'torch_imported_in_qualifier':'torch' in sys.modules,
    'original_v3_source_or_results_modified':False,'production_mutated':False,'v4_science_executed':False,
    'cost':{'wall_seconds':time.monotonic()-START,'parent_cpu_seconds':time.process_time()-CPU,
        'child_cpu_seconds':children_after.ru_utime+children_after.ru_stime-children_before.ru_utime-children_before.ru_stime,
        'parent_peak_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024},
    'limits':{'RLIMIT_AS':list(resource.getrlimit(resource.RLIMIT_AS)),'RLIMIT_CPU':list(resource.getrlimit(resource.RLIMIT_CPU)),
        'outer_wall_seconds':60,'preflight_timeout_seconds':40,'threads':len(list(Path('/proc/self/task').iterdir()))}}
write(STAGE/'qualification.private.json',canonical(result)+b'\n')
print(json.dumps({'status':result['status'],'package_count':verified['package_count'],'python':verified['python'],
    'runtime_versions_sha256':verified['sha256'],'new_v4_plan_sha256':plan_sha,'preflight_terminal_sha256':sha(terminal_raw),
    'cost':result['cost'],'model_loads':0,'full_forwards':0,'new_admission_created':False},sort_keys=True))
