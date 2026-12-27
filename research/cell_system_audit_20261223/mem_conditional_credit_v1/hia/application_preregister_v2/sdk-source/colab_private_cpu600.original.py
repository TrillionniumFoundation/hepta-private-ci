"""Independent CPU600 private-input protocol; v1 remains an unchanged module.

Imported locally by the normal adapter and copied as reviewed source to its
already-bound kernel. Payload bytes travel only through authenticated Contents.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import zipfile

SCHEMA = 'hepta-colab-private-inputs-cpu600-v1'
ATTESTATION = 'hepta-input-attestation.json'
RESOURCE_ATTESTATION = 'hepta-process-resources.json'
MAX_FILES, MAX_FILE, MAX_TOTAL, MAX_BUNDLE = 16, 4 << 20, 8 << 20, 9 << 20
PROCESS_PROFILE = {
    'name': 'private-cpu-process-600-as16g-v1', 'wall_seconds': 600,
    'cpu_soft_seconds': 550, 'cpu_hard_seconds': 560,
    'address_space_bytes': 16 << 30, 'file_bytes': 4 << 20,
    'nofile': 64, 'core_bytes': 0, 'nice': 15, 'affinity_count': 1,
    'scope': 'scientific-child-process', 'cgroup_enforced': False,
    'aggregate_memory_or_CPU_quota_claimed': False,
}


class PrivateInputError(ValueError):
    pass


def require(value, code):
    if not value:
        raise PrivateInputError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(body):
    return hashlib.sha256(body).hexdigest()


def unique_json(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            require(key not in value, 'PRIVATE_DUPLICATE_JSON_KEY')
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: require(False, 'PRIVATE_NONFINITE_JSON'))


def regular_bytes(path, maximum, *, expected=None, owner_private=False):
    path = Path(path)
    require(path.is_absolute() and '..' not in path.parts, 'PRIVATE_ABSOLUTE_PATH_REQUIRED')
    for parent in (path, *path.parents):
        require(not parent.is_symlink(), 'PRIVATE_SYMLINK_PATH')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                'PRIVATE_REGULAR_SINGLE_LINK_REQUIRED')
        require(0 <= before.st_size <= maximum, 'PRIVATE_FILE_SIZE_LIMIT')
        if owner_private:
            require(before.st_uid == os.geteuid() and not before.st_mode & 0o077,
                    'PRIVATE_LOCAL_SOURCE_NOT_PRIVATE')
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_nlink')
    current = path.lstat()
    require(all(getattr(before, k) == getattr(after, k) == getattr(current, k)
                for k in fields), 'PRIVATE_SOURCE_CHANGED')
    require(len(raw) <= maximum, 'PRIVATE_FILE_SIZE_LIMIT')
    if expected is not None:
        require(len(raw) == expected['bytes'] and digest(raw) == expected['sha256'],
                'PRIVATE_SOURCE_IDENTITY_MISMATCH')
    return raw


def declaration(raw, task_id):
    value = unique_json(raw)
    require(isinstance(value, dict) and set(value) ==
            {'schema', 'owning_task', 'is_private', 'license_name', 'total_bytes', 'files'},
            'PRIVATE_MANIFEST_FIELDS')
    require(value['schema'] == 'hepta-private-input-manifest-v1'
            and value['owning_task'] == task_id and value['is_private'] is True,
            'PRIVATE_MANIFEST_OWNER_OR_SCHEMA')
    require(isinstance(value['license_name'], str)
            and re.fullmatch(r'[A-Za-z0-9_.-]{1,80}', value['license_name']), 'PRIVATE_LICENSE_FIELD')
    files = value['files']
    require(isinstance(files, list) and 1 <= len(files) <= MAX_FILES, 'PRIVATE_FILE_COUNT')
    names, inventory = set(), []
    for row in files:
        require(isinstance(row, dict) and set(row) == {'name', 'path', 'bytes', 'sha256'},
                'PRIVATE_FILE_FIELDS')
        name = row['name']
        require(isinstance(name, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,119}', name)
                and name not in names and name not in {'manifest.json', ATTESTATION, RESOURCE_ATTESTATION},
                'PRIVATE_FILE_NAME')
        require(type(row['bytes']) is int and 0 < row['bytes'] <= MAX_FILE
                and isinstance(row['sha256'], str) and re.fullmatch(r'[a-f0-9]{64}', row['sha256'])
                and isinstance(row['path'], str) and Path(row['path']).is_absolute(),
                'PRIVATE_FILE_IDENTITY')
        names.add(name)
        inventory.append({k: row[k] for k in ('name', 'bytes', 'sha256')})
    total = sum(row['bytes'] for row in inventory)
    require(type(value['total_bytes']) is int and value['total_bytes'] == total <= MAX_TOTAL,
            'PRIVATE_TOTAL_SIZE')
    return value, inventory


def pack_declared(raw, task_id):
    require(len(raw) <= 128 << 10, 'PRIVATE_MANIFEST_SIZE')
    value, inventory = declaration(raw, task_id)
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, 'w', compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
        for name, body in [('manifest.json', raw)] + [
                (row['name'], regular_bytes(row['path'], MAX_FILE, expected=row, owner_private=True))
                for row in value['files']]:
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(info, body)
    bundle = memory.getvalue()
    require(len(bundle) <= MAX_BUNDLE, 'PRIVATE_ARCHIVE_SIZE')
    return value, inventory, bundle


def plan_contract(raw, task_id):
    _value, _inventory, bundle = pack_declared(raw, task_id)
    return {'schema': SCHEMA, 'archive': {'bytes': len(bundle), 'sha256': digest(bundle)},
            'process_profile': PROCESS_PROFILE.copy(),
            'protocol_sha256': digest(Path(__file__).read_bytes())}


def snapshot(manifest_path, expected_sha, binding):
    require(set(binding) == {'task_id', 'intent_sha256', 'account_identity_sha256'}, 'PRIVATE_ROUTER_BINDING')
    require(all(isinstance(binding[k], str) and re.fullmatch(r'[a-f0-9]{64}', binding[k])
                for k in ('intent_sha256', 'account_identity_sha256')), 'PRIVATE_ROUTER_DIGEST')
    raw = regular_bytes(manifest_path, 128 << 10, owner_private=True)
    require(digest(raw) == expected_sha, 'PRIVATE_MANIFEST_HASH')
    value, inventory, bundle = pack_declared(raw, binding['task_id'])
    return {'schema': SCHEMA, 'router_binding': binding, 'manifest_sha256': expected_sha,
            'files': inventory, 'total_bytes': value['total_bytes'],
            'archive': {'bytes': len(bundle), 'sha256': digest(bundle)},
            'process_profile': PROCESS_PROFILE.copy(),
            'protocol_sha256': digest(Path(__file__).read_bytes())}, bundle


def router_contract(record):
    intent = record['intent']
    expected = dict(intent['colab_private_input_protocol'])
    expected.update(router_binding={'task_id': record['request_id'], 'intent_sha256': record['digest'],
                    'account_identity_sha256': record['account_identity_sha256']},
                    manifest_sha256=intent['private_input_manifest_sha256'],
                    files=intent['private_input_files'], total_bytes=intent['private_input_total_bytes'])
    return expected


def router_contract_matches(record, observed):
    return observed == router_contract(record)


def create_file(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def identity(payload):
    return {k: payload[k] for k in ('job_id', 'payload_sha256', 'endpoint', 'kernel_id', 'session_id')}


def contract(payload):
    value = payload['private_inputs']
    require(isinstance(value, dict) and set(value) ==
            {'schema', 'router_binding', 'manifest_sha256', 'files', 'total_bytes',
             'archive', 'process_profile', 'protocol_sha256'}, 'PRIVATE_CONTRACT_FIELDS')
    require(value['schema'] == SCHEMA and value['process_profile'] == PROCESS_PROFILE,
            'PRIVATE_PROTOCOL_OR_RESOURCE_PROFILE')
    require(payload['wall_seconds'] == PROCESS_PROFILE['wall_seconds'], 'PRIVATE_FIXED_WALL')
    require(ATTESTATION in payload['artifacts'] and RESOURCE_ATTESTATION in payload['artifacts'],
            'PRIVATE_ATTESTATION_ARTIFACT_REQUIRED')
    require(type(value['archive']['bytes']) is int and 0 < value['archive']['bytes'] <= MAX_BUNDLE,
            'PRIVATE_ARCHIVE_SIZE')
    root = Path(payload['remote_dir'])
    require(root.is_absolute() and str(root).startswith('/content/') and '..' not in root.parts,
            'PRIVATE_REMOTE_ROOT')
    stage = root.with_name(root.name + '.private-inputs-cpu600-v1')
    claim = identity(payload) | {'private_inputs': value, 'code_sha256': payload['code_sha256']}
    return value, stage, claim


def prepare_remote(payload):
    value, stage, claim = contract(payload)
    for path in (stage, *stage.parents):
        require(not path.is_symlink(), 'PRIVATE_REMOTE_SYMLINK')
    stage.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    stage.mkdir(mode=0o700, exist_ok=False)
    create_file(stage / 'claim.json', canonical(claim))
    print(json.dumps({'job_id': payload['job_id'], 'private_inputs_claimed': True,
                      'scientific_child_started': False}), flush=True)


def stage_before_child(payload, work):
    value, stage, claim = contract(payload)
    require(unique_json(regular_bytes(stage / 'claim.json', 65536)) == claim, 'PRIVATE_REMOTE_CLAIM')
    raw = regular_bytes(stage / 'inputs.zip', MAX_BUNDLE, expected=value['archive'])
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        names = [row.filename for row in infos]
        require(len(names) == len(set(names)) and set(names) ==
                {'manifest.json', *(row['name'] for row in value['files'])} and not archive.comment,
                'PRIVATE_ARCHIVE_NAMESPACE')
        require(all(row.compress_type == zipfile.ZIP_STORED and not row.flag_bits & 1
                    and stat.S_ISREG(row.external_attr >> 16) and not row.is_dir() for row in infos),
                'PRIVATE_ARCHIVE_ENTRY')
        require(sum(row.file_size for row in infos) <= MAX_TOTAL + (128 << 10), 'PRIVATE_ARCHIVE_EXPANSION')
        manifest = archive.read('manifest.json')
        require(len(manifest) <= 128 << 10 and digest(manifest) == value['manifest_sha256'], 'PRIVATE_REMOTE_MANIFEST')
        declared, inventory = declaration(manifest, value['router_binding']['task_id'])
        require(inventory == value['files'] and declared['total_bytes'] == value['total_bytes'],
                'PRIVATE_REMOTE_INVENTORY')
        inputs = Path(work).parent / 'inputs'
        inputs.mkdir(mode=0o700, exist_ok=False)
        for row in inventory:
            body = archive.read(row['name'])
            require(len(body) == row['bytes'] and digest(body) == row['sha256'], 'PRIVATE_REMOTE_FILE')
            create_file(inputs / row['name'], body)
    verify_inputs(payload, inputs)
    receipt = attestation(payload, inputs, after=False)
    create_file(Path(work) / ATTESTATION, canonical(receipt))
    return inputs


def verify_inputs(payload, inputs):
    value = payload['private_inputs']
    require({path.name for path in Path(inputs).iterdir()} == {row['name'] for row in value['files']},
            'PRIVATE_INPUT_NAMESPACE_CHANGED')
    for row in value['files']:
        regular_bytes(Path(inputs) / row['name'], MAX_FILE, expected=row)


def stage_after_child(payload, work, inputs):
    verify_inputs(payload, inputs)
    path = Path(work) / ATTESTATION
    receipt = unique_json(regular_bytes(path, 65536))
    expected = attestation(payload, inputs, after=False)
    require(receipt == expected, 'PRIVATE_ATTESTATION_CHANGED')
    receipt['all_file_bytes_unchanged_after_child'] = True
    temporary = path.with_name(path.name + '.after.tmp')
    create_file(temporary, canonical(receipt))
    os.replace(temporary, path)


def attestation(payload, inputs, *, after):
    value = payload['private_inputs']
    return identity(payload) | {'schema': 'hepta-colab-private-input-attestation-cpu600-v1',
        'manifest_sha256': value['manifest_sha256'], 'files': value['files'], 'total_bytes': value['total_bytes'],
        'router_binding': value['router_binding'], 'all_file_bytes_verified_before_child': True,
        'all_file_bytes_unchanged_after_child': True if after else None, 'input_root': str(inputs)}


def verify_resource_receipt(value, payload):
    require(value.get('schema') == 'hepta-colab-private-process-resource-cpu600-v1'
            and value.get('profile') == PROCESS_PROFILE and value.get('cgroup_enforced') is False,
            'PRIVATE_RESOURCE_RECEIPT_PROFILE')
    require(value.get('identity') == identity(payload)
            and value.get('code_sha256') == payload['code_sha256'], 'PRIVATE_RESOURCE_RECEIPT_IDENTITY')
    maxima = {'CPU': (550, 560), 'AS': (16 << 30, 16 << 30), 'FSIZE': (4 << 20, 4 << 20),
              'NOFILE': (64, 64), 'CORE': (0, 0)}
    for name, bounds in maxima.items():
        observed = value.get('actual_rlimits', {}).get(name)
        require(isinstance(observed, list) and len(observed) == 2
                and all(type(v) is int and 0 <= v <= upper for v, upper in zip(observed, bounds)),
                'PRIVATE_RESOURCE_RECEIPT_LIMIT')
    require(isinstance(value.get('affinity'), list) and len(value['affinity']) == 1
            and type(value['affinity'][0]) is int and value['affinity'][0] >= 0
            and type(value.get('nice')) is int and value['nice'] >= 15,
            'PRIVATE_RESOURCE_RECEIPT_AFFINITY')


def child_bootstrap(payload, work, inputs):
    # This executes only in the new scientific child. It does not change its
    # authenticated parent kernel's limits or claim a cgroup/aggregate limit.
    resource_path = str(Path(work) / RESOURCE_ATTESTATION)
    profile = payload['private_inputs']['process_profile']
    return '''import os,resource,runpy,sys,json
os.umask(0o077)
p = ''' + repr(profile) + '''
def lower(kind,soft,hard):
    a,b=resource.getrlimit(kind)
    cap=lambda old,new:new if old==resource.RLIM_INFINITY else min(old,new)
    hard=cap(b,hard); resource.setrlimit(kind,(min(cap(a,soft),hard),hard))
    return list(resource.getrlimit(kind))
limits={"CPU":lower(resource.RLIMIT_CPU,p["cpu_soft_seconds"],p["cpu_hard_seconds"]),
 "AS":lower(resource.RLIMIT_AS,p["address_space_bytes"],p["address_space_bytes"]),
 "FSIZE":lower(resource.RLIMIT_FSIZE,p["file_bytes"],p["file_bytes"]),
 "NOFILE":lower(resource.RLIMIT_NOFILE,p["nofile"],p["nofile"]),
 "CORE":lower(resource.RLIMIT_CORE,0,0)}
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
if os.nice(0)<p["nice"]: os.nice(p["nice"]-os.nice(0))
for key in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS",
            "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS",
            "RAYON_NUM_THREADS"):
    os.environ[key]="1"
for key in ("HF_HUB_OFFLINE","TRANSFORMERS_OFFLINE","PYTHONDONTWRITEBYTECODE"):
    os.environ[key]="1"
record={"schema":"hepta-colab-private-process-resource-cpu600-v1","profile":p,
 "identity":''' + repr(identity(payload)) + ''',"code_sha256":''' + repr(payload['code_sha256']) + ''',
 "actual_rlimits":limits,"affinity":sorted(os.sched_getaffinity(0)),"nice":os.nice(0),
 "python":sys.version,"python_executable":sys.executable,"pid":os.getpid(),
 "cgroup_enforced":False,"source_imports_before_limits":False}
with open(''' + repr(resource_path) + ''',"x") as f:
    json.dump(record,f,sort_keys=True,separators=(",",":")); f.flush(); os.fsync(f.fileno())
os.environ["HEPTA_PRIVATE_INPUT_ROOT"]=''' + repr(str(inputs)) + '''
os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]=''' + repr(str(Path(work) / ATTESTATION)) + '''
sys.argv=[sys.argv[1]]
runpy.run_path(sys.argv[0],run_name="__main__")
'''
