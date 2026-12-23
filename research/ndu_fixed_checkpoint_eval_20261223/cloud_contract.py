"""Explicit fixed-checkpoint evaluation under unchanged native private600 limits."""
import hashlib
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import resource
import sys

import bank_archive as bank
import heldout_checkpoints as cp

PROFILE = 'private-ml-cpu600-as16g-art96m-v1'
CONTRACT_SHA = '5262a4deef15c0351b85daf87ff8afea07fc8582ce7f865f4adcae45cf7bf625'
PROCESS = dict(name='private-cpu-process-600-as16g-v1', wall_seconds=600,
    cpu_soft_seconds=550, cpu_hard_seconds=560, address_space_bytes=16 << 30,
    file_bytes=4 << 20, nofile=64, core_bytes=0, nice=15, affinity_count=1,
    scope='scientific-child-process', cgroup_enforced=False,
    aggregate_memory_or_CPU_quota_claimed=False)
CAPS = dict(CPU=(550,560), AS=(16 << 30,16 << 30), FSIZE=(4 << 20,4 << 20),
            NOFILE=(64,64), CORE=(0,0))
PACKAGES = {'torch','numpy','scipy','mpmath'}
ARTIFACTS = [*(f'natural-result-{i:02d}.zip.part' for i in range(24)),
    'natural-volume-index.json', 'natural-transport-status.json',
    'hepta-input-attestation.json', 'hepta-process-resources.json']


def digest(value):
    return isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value) is not None


def validate_environment(value):
    if (set(value) != {'python','packages','module_entry_identities','qualification'}
            or value['python'] != '3.13.18' or set(value['packages']) != PACKAGES
            or set(value['module_entry_identities']) != PACKAGES
            or value['packages']['torch'] != '2.14.1+cpu'
            or any(not isinstance(v,str) or not v for v in value['packages'].values())):
        raise ValueError('Exact completed Colab qualification environment required')
    for item in value['module_entry_identities'].values():
        if (set(item) != {'bytes','sha256'} or type(item['bytes']) is not int
                or not 0 < item['bytes'] <= 1024**2 or not digest(item['sha256'])):
            raise ValueError('Four observed actual module-entry identities required')
    q = value['qualification']
    if (set(q) != {'artifact_sha256','audit_sha256','passed'} or q['passed'] is not True
            or not digest(q['artifact_sha256']) or not digest(q['audit_sha256'])):
        raise ValueError('Completed independently audited qualification binding required')



CORE_SNAPSHOT_SHA = 'cae065951c9e915448a5077bee0fd6491c6d45ccbf73d6da6e1ddb9327d55a64'
CORE_MANIFEST_SHA = '2e738f3ed27cb6dc3b4cf260b426dc8675ff5bf46fd65b3f562581d97d85f937'
PROTOCOL_SHA = 'e2f97a3828790577a0582b01dd86794a4ffcadc3ad99e41c5ec70c4ff1ffd75f'
ENVIRONMENT_SHA = '363983cdb8f71767404cfc86a5d59cfaf5dbe9c68dd19ee2c5e0dd01df7b7821'
BANK_INPUT = dict(name='natural-bank.zip',bytes=2803293,
    sha256='173987dba2cc71f5bde849dc07b06d7b3b6d14143f4cb4737c02d4672d6d63e5')


def object_digest(value):
    raw = (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    return hashlib.sha256(raw).hexdigest()


def private_input_rows(config):
    return sorted(config['private_input_files'],key=lambda row:row['name'])


def validate_config(config):
    fields = {'schema','owning_task','mode','arm','cooperative_seconds',
        'resource_profile','resource_contract_sha256','input_manifest_sha256',
        'private_input_files','core_manifest_sha256','environment',
        'source_manifest_sha256','protocol_sha256','independent_reader_manifest_sha256'}
    if (type(config) is not dict or set(config) != fields
            or config['schema'] != 'fixed-pair-eval-private600-execution-v1'
            or type(config['owning_task']) is not str or not 0 < len(config['owning_task']) <= 256
            or config['mode'] != 'fixed-checkpoint-eval' or config['arm'] != 'phase_trainable'
            or type(config['cooperative_seconds']) is not int or config['cooperative_seconds'] != 576
            or config['resource_profile'] != PROFILE
            or config['resource_contract_sha256'] != CONTRACT_SHA
            or config['core_manifest_sha256'] != CORE_MANIFEST_SHA
            or config['protocol_sha256'] != PROTOCOL_SHA
            or not all(digest(config[k]) for k in ('input_manifest_sha256',
                'source_manifest_sha256','independent_reader_manifest_sha256'))):
        raise ValueError('Exact explicitly versioned fixed-pair eval configuration required')
    rows = config['private_input_files']
    if type(rows) is not list or len(rows) != 6:
        raise ValueError('Six bounded original private inputs required')
    seen = {}
    for row in rows:
        if (type(row) is not dict or set(row) != {'name','bytes','sha256'}
                or type(row['name']) is not str or row['name'] in seen
                or type(row['bytes']) is not int or not 0 < row['bytes'] <= 4194304
                or not digest(row['sha256'])):
            raise ValueError('Exact unique private file descriptors required')
        seen[row['name']] = row
    if (tuple(sorted(seen)) != cp.INPUT_NAMES or rows != private_input_rows(config)
            or sum(r['bytes'] for r in rows) > 8388608
            or seen['natural-bank.zip'] != BANK_INPUT):
        raise ValueError('Declared private input namespace/real byte total differs')
    exact = {'initial.f32le':cp.INITIAL,
        'initial.layout.json':cp.LAYOUTS['initial'],'head8.layout.json':cp.LAYOUTS['head8']}
    for name,expected in exact.items():
        if seen[name] != dict(name=name,**expected):
            raise ValueError('Complete original checkpoint/layout input differs: '+name)
    if (seen['head8-head0-span.f32le']['bytes'] != cp.LENGTH
            or seen['checkpoint-reconstruction.json']['bytes'] > 16384):
        raise ValueError('Fixed span or bounded complete reconstruction descriptor required')
    validate_environment(config['environment'])
    if object_digest(config['environment']) != ENVIRONMENT_SHA:
        raise ValueError('Completed actual qualification environment differs')


def resource_guard(work, source, config):
    validate_config(config)
    work = Path(work)
    if sys.platform != 'linux' or work.resolve() != work or work.name != 'work':
        raise ValueError('Canonical native private600 work directory required')
    native = bank.parse(bank.read(work/'hepta-process-resources.json',65536))
    inp = bank.parse(bank.read(work/'hepta-input-attestation.json',65536))
    source_raw = bank.read(Path(source),262144)
    source_sha = hashlib.sha256(source_raw).hexdigest()
    if (native.get('schema') != 'hepta-colab-private-process-resource-cpu600-v1'
            or native.get('profile') != PROCESS or native.get('cgroup_enforced') is not False
            or native.get('source_imports_before_limits') is not False
            or native.get('code_sha256') != source_sha or native.get('pid') != os.getpid()
            or native.get('python') != sys.version or native.get('python_executable') != sys.executable):
        raise ValueError('Native pre-import process receipt does not bind this child/source')
    observed = {}
    for name, maxima in CAPS.items():
        limits = list(resource.getrlimit(getattr(resource,'RLIMIT_'+name)))
        if (native.get('actual_rlimits',{}).get(name) != limits
                or any(type(v) is not int or not 0 <= v <= m for v,m in zip(limits,maxima))):
            raise ValueError('Actual child rlimits differ or exceed the fixed profile')
        observed[name] = limits
    affinity, nice = sorted(os.sched_getaffinity(0)), os.nice(0)
    if (len(affinity) != 1 or affinity != native.get('affinity')
            or nice < 15 or nice != native.get('nice')):
        raise ValueError('Actual single affinity/nice differs from native receipt')
    ident = native.get('identity')
    if (not isinstance(ident,dict) or set(ident) !=
            {'job_id','payload_sha256','endpoint','kernel_id','session_id'}
            or any(inp.get(k) != v for k,v in ident.items())
            or inp.get('schema') != 'hepta-colab-private-input-attestation-cpu600-v1'
            or inp.get('manifest_sha256') != config['input_manifest_sha256']
            or inp.get('files') != private_input_rows(config)
            or inp.get('total_bytes') != sum(row['bytes'] for row in private_input_rows(config))
            or inp.get('router_binding',{}).get('task_id') != config['owning_task']
            or inp.get('all_file_bytes_verified_before_child') is not True
            or inp.get('all_file_bytes_unchanged_after_child') is not None):
        raise ValueError('Native private input attestation/binding differs')
    inputs = Path(os.environ.get('HEPTA_PRIVATE_INPUT_ROOT',''))
    if (not inputs.is_absolute() or inputs.resolve() != inputs
            or inputs != work.parent/'inputs' or inp.get('input_root') != str(inputs)
            or os.environ.get('HEPTA_PRIVATE_INPUT_ATTESTATION') != str(work/'hepta-input-attestation.json')
            or sorted(p.name for p in inputs.iterdir()) != [row['name'] for row in private_input_rows(config)]):
        raise ValueError('Actual native sibling input root differs')
    for name in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS',
                 'NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS','RAYON_NUM_THREADS'):
        if os.environ.get(name) != '1':
            raise ValueError('Native one-thread pre-import environment differs')
    free = os.statvfs(work)
    free_bytes = free.f_bavail*free.f_frsize
    if free_bytes < 1024**3:
        raise ValueError('One GiB observed free storage required for retained originals')
    return inputs, dict(profile=PROFILE, contract_sha256=CONTRACT_SHA,
        actual_rlimits=observed, affinity=affinity, nice=nice,
        cgroup_enforced=False, aggregate_memory_or_CPU_quota_claimed=False,
        source_sha256=source_sha, observed_free_storage_bytes=free_bytes,
        storage_reservation_claimed=False, native_identity=ident,
        before_input_attestation_verified=True, after_input_attestation_check_pending=True)


def import_environment(expected):
    validate_environment(expected)
    if sys.version.split()[0] != expected['python']:
        raise ValueError('Qualified actual Python version differs')
    metadata = {name: importlib.metadata.version(name) for name in expected['packages']}
    if metadata != expected['packages']:
        raise ValueError('Qualified four package metadata versions differ')
    actual, entries = {}, {}
    for name in ('torch','numpy','scipy','mpmath'):
        package = importlib.import_module(name)
        actual[name] = str(package.__version__)
        path = Path(package.__file__)
        raw = path.read_bytes()
        if len(raw) > 1024**2:
            raise ValueError('Module entry exceeded admitted bound')
        entries[name] = dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    if actual != metadata or entries != expected['module_entry_identities']:
        raise ValueError('Actual imported module versions/entry bytes differ from qualification')
    import torch
    if torch.version.cuda is not None:
        raise ValueError('Only the qualified CPU Torch is admitted')
    return dict(python=sys.version, packages=metadata, actual_module_versions=actual,
        module_entry_identities=entries, qualification=expected['qualification'],
        whole_dependency_package_identity_claimed=False)


def provider_log_sizes(work):
    result = {}
    for name in ('stdout','stderr'):
        path = Path(work).parent/(name+'.bin')
        if path.is_symlink() or not path.is_file():
            raise ValueError('Expected original provider log file missing')
        size = path.stat().st_size
        if not 0 <= size <= 8*1024**2:
            raise ValueError('Provider log exceeds native retained cap')
        result[name] = size
    return result
