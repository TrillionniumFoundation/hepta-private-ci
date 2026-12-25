"""Prepare a fresh 93-source evaluation; no Reader, solver, labels or native calls."""
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

OLD_SOURCE = Path('/home/qian-qi/hepta-cell-fcf2-bvls-bounded-static-20261225-v1')
OLD_PREP = Path('/home/qian-qi/hepta-cell-fcf2-bvls-bounded-preparation-20261225-v1')
OLD_RUN = Path('/home/qian-qi/hepta-cell-fcf2-bvls-bounded-run-20261225-v1')
COLD = Path('/home/qian-qi/hepta-cell-fcf2-bvls-cold-result-20261225-v2')
COLD_SOURCE = Path('/home/qian-qi/hepta-cell-fcf2-bvls-cold-source-20261225-v2')
OLD_JOB = Path('/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/1a2ac0298f6-d253-24104')
COLD_JOB = Path('/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/1a2ac128058-d253-242f9')
SOURCE = Path('/home/qian-qi/hepta-cell-fcf2-bvls-validation-static-20261225-v2')
PREP = Path('/home/qian-qi/hepta-cell-fcf2-bvls-validation-preparation-20261225-v2')
OUTPUT = Path('/home/qian-qi/hepta-cell-fcf2-bvls-validation-run-20261225-v2')
TRANSPORT = Path('/home/qian-qi/bvlsval25v2')
EXPECTED = {
    'source/bounded_validation_entry.py': '0d5eeff5214264b6b04290d90ec8354dfe4694fcd4f3d435e35a3de5bb0ebeb6',
    'source/bounded_validation_gate.py': '92ccf0bc9b1b55c8e99481bfc75c217f4cabb891183217c6f3fce1a9a080532d',
    'source/bounded_validation_access.py': 'dac26639591ec77868c8a3d7a941886cb4bc9fa52345236e1b4ed53bc706b09e',
}

def require(value, message):
    if not value:
        raise ValueError(message)

def read(path, size=None, sha=None):
    path = Path(path)
    require(path.is_absolute() and all(not p.is_symlink() for p in (path, *path.parents)), 'original unaliased path')
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 8*1048576, 'bounded original regular source/control')
    value = path.read_bytes()
    require(path.lstat() == before and len(value) == before.st_size, 'unchanged complete bytes')
    require(size is None or len(value) == size, 'literal size')
    require(sha is None or hashlib.sha256(value).hexdigest() == sha, 'literal source hash')
    return value

def pin(path):
    value = read(path)
    return {'path': str(path), 'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest()}

def from_pin(value):
    return json.loads(read(value['path'], value['bytes'], value['sha256']))

def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        require(f.write(value) == len(value), 'complete create-only write')
        f.flush()
        os.fsync(f.fileno())
    return pin(path)

def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()

payload_raw = sys.stdin.buffer.read(1048577)
require(len(payload_raw) <= 1048576, 'bounded source-only transport')
payload = json.loads(payload_raw)
old_manifest_raw = read(OLD_SOURCE/'SOURCE_MANIFEST.json', 15442, '9f1f53c1d7c5408509d208321768b1ba092a70b5371fb62872338f3b2169ae6e')
old_manifest = json.loads(old_manifest_raw)
old_inputs_raw = read(OLD_PREP/'EXECUTION_INPUTS.json', 6037, '325bb15f95dcd418330e954f3c6b3a9780213679f38cce8eafe35644fe8f6be0')
old = json.loads(old_inputs_raw)
read(OLD_PREP/'ROOT_GO.json', 1036, '76c5034b8d6dcbde3ede64dc801fef33bec99279938f0800caf3b693837268d0')
original = json.loads(read(OLD_RUN/'INTEGRATION_RESULT.json', 11080, '135bd52ef0054d13e1bf28fe0766ca440589da23d32ede10804c54e320562abe'))
fitted = from_pin(original['candidate_result'])['actual_fit']
cold = json.loads(read(COLD/'COLD_CHECK_RESULT.json', 4686, 'd59171a35d2644cd0f932fe797836cad185dacd0dee8efe55bcabf790bd69e74'))
require(cold['status'] == 'ALL_BOUNDED_ORIGINALS_VERIFIED', 'actual independent cold completion')
require(old['source_manifest'] == pin(OLD_SOURCE/'SOURCE_MANIFEST.json'), 'actual original source identity')
protected = [OLD_SOURCE, OLD_PREP, OLD_RUN, COLD, COLD_SOURCE, OLD_JOB, COLD_JOB,
             Path(old['curator_result']['path']).parent, Path(old['base_execution_inputs']['path']).parent]
new_roots = [SOURCE, PREP, OUTPUT, TRANSPORT]
require(all(not p.exists() and p.parent.is_dir() for p in new_roots), 'all fresh separate roots')
require(all(not p.resolve().is_relative_to(q.resolve()) and not q.resolve().is_relative_to(p.resolve())
            for p in new_roots for q in protected), 'outside every original control, source, data and result root')
require(all(not p.is_relative_to(q) for p in new_roots for q in new_roots if p != q), 'independent new roots')
ready = {}
for item in old_manifest['files']:
    name = item['path']
    require(not Path(name).is_absolute() and '..' not in Path(name).parts and name not in ready, 'unique relative source')
    ready[name] = read(OLD_SOURCE/name, item['bytes'], item['sha256'])
require(len(ready) == 90 and set(payload['files']) == set(EXPECTED), 'exact old90 plus new3')
for name, entry in payload['files'].items():
    value = base64.b64decode(entry['content_base64'], validate=True)
    require(len(value) == entry['bytes'] and hashlib.sha256(value).hexdigest() == entry['sha256'] == EXPECTED[name], 'exact reviewed overlay')
    ready[name] = value
SOURCE.mkdir(mode=0o700)
PREP.mkdir(mode=0o700)
put(PREP/'STAGING_INPUT.json', payload_raw)
members = []
for name, value in sorted(ready.items()):
    actual = put(SOURCE/name, value)
    members.append({'path': name, 'bytes': actual['bytes'], 'sha256': actual['sha256']})
manifest = {'schema': 'hepta.learn.har.a4-sources.v2', 'scientific_protocol_sha256': old['protocol_sha256'],
            'files': members, 'parent_manifest': old['source_manifest'], 'unchanged_original_members': 90,
            'new_validation_sources': sorted(EXPECTED), 'scientific_execution_by_preparer': False}
manifest_pin = put(SOURCE/'SOURCE_MANIFEST.json', encoded(manifest))
copied = ('a2_binary','a2_capacity_admission','a2_parent_qualification','a2_qualification',
          'a2_source_manifest','baseline_dependencies','curator_result','encoding_files','libraries',
          'python','runtime_owner_contract','owner_valid_from_ms','owner_expires_ms','protocol_sha256')
config = {name: old[name] for name in copied}
config.update(schema='hepta.learn.bvls-paired-validation-inputs.v1',
              study_id='cell-fcf2-bvls-paired-validation-20261225-v2', source_root=str(SOURCE),
              source_manifest=manifest_pin, output_directory=str(OUTPUT), transport_root=str(TRANSPORT),
              scope=payload['scope'], original_execution_inputs=pin(OLD_PREP/'EXECUTION_INPUTS.json'),
              original_execution_go=pin(OLD_PREP/'ROOT_GO.json'), original_integration_result=pin(OLD_RUN/'INTEGRATION_RESULT.json'),
              original_exit=pin(OLD_JOB/'exit.json'), original_exit_witness=pin(OLD_JOB/'exit.witness.json'),
              candidate=fitted['candidate']['candidate'], parent=fitted['candidate']['original_parent'],
              profile=fitted['profile'], cold_check_result=pin(COLD/'COLD_CHECK_RESULT.json'),
              cold_request=pin(COLD_JOB/'request.json'), cold_exit=pin(COLD_JOB/'exit.json'),
              cold_exit_witness=pin(COLD_JOB/'exit.witness.json'))
inputs = put(PREP/'EXECUTION_INPUTS.json', encoded(config))
go = {'schema': 'hepta.learn.bvls-paired-validation-go.v1', 'status': 'GO',
      'stage': 'paired_v1_existing_bvls_candidate', 'execution_inputs_sha256': inputs['sha256'],
      'source_manifest_sha256': manifest_pin['sha256'], 'scope': payload['scope']}
go_pin = put(PREP/'ROOT_GO.json', encoded(go))
result = {'schema': 'hepta.learn.bvls-validation-preparation.v1', 'status': 'SOURCE_READY_NOT_EXECUTED',
          'sources': 93, 'source_manifest': manifest_pin, 'execution_inputs': inputs, 'execution_go': go_pin,
          'new_output': str(OUTPUT), 'new_transport': str(TRANSPORT), 'original_profile': config['profile'],
          'new_Reader_native_solver_labels_E_calls': 0, 'original_files_changed': False,
          'all_new_roots_outside_original_source_control_data_result_roots': True}
selected = put(PREP/'RESULT.json', encoded(result))
print(json.dumps({'result': selected, **result}, sort_keys=True))
