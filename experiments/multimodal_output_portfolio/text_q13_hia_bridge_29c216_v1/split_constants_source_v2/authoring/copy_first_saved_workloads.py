"""Copy two role-first workloads from a fixed saved archive; no Core execution.

The parent explicitly authorized this metadata-only first-188 extraction.
No candidate/domain/helper module is imported. Checks below concern saved
JSON values and source identities, never compute a new expected value.
"""
import base64
import copy
import hashlib
import json
import os
import zipfile
from pathlib import Path

ROOT = Path('/workspace/scratch/29c21622cfa1')
OUT = Path('/dev/shm/runtime_hia_q13_split_constants_v2')
ARCHIVE = ROOT / 'root_q13_composed_actual_v1/first_extraction_v1.original.zip'
ARCHIVE_BYTES = 4700812
ARCHIVE_SHA = '5bc800337f8894433124a50cc7606e70302184b96d187a43b985f649899018d6'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')


def save(name, data):
    path = OUT / name
    with path.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    assert path.read_bytes() == data
    return {'path': name, 'bytes': len(data), 'sha256': digest(data)}


archive_raw = ARCHIVE.read_bytes()
assert len(archive_raw) == ARCHIVE_BYTES and digest(archive_raw) == ARCHIVE_SHA
(OUT / 'first_workloads').mkdir(exist_ok=False)
whole_map_raw = None
pins = []
with zipfile.ZipFile(ARCHIVE) as z:
    whole_map_raw = z.read('extract/COMPOSITION_MAP.json')
    whole_map = json.loads(whole_map_raw)
    assert len(whole_map['cases']) == 4512 and len(whole_map['classes']) == 752
    assert len(whole_map['workloads']) == 24
    assert whole_map['native_actuals_not_yet_present'] is True
    previous_workloads = {}
    previous_classes = {}
    for role, batch in [('sum', 0), ('affine', 20)]:
        cases, mappings, original_bindings = [], [], []
        for local in range(188):
            if role == 'sum':
                ci, step = divmod(local, 5)
            else:
                ci, step = local, 5
            global_case = ci * 6 + step
            old_map = whole_map['cases'][global_case]
            assert old_map['global_case'] == global_case
            assert old_map['class_index'] == ci and old_map['step'] == step
            old_batch, old_local = divmod(global_case, 188)
            if old_batch not in previous_workloads:
                p = whole_map['workloads'][old_batch]['workload']
                raw = z.read('extract/' + p['path'])
                assert len(raw) == p['bytes'] and digest(raw) == p['sha256']
                previous_workloads[old_batch] = json.loads(raw)
            old_case = previous_workloads[old_batch]['cases'][old_local]
            assert old_case['function'] == 'q13_compose'
            assert type(old_case['arguments']) is list and len(old_case['arguments']) == 6
            assert all(type(x) is int and 0 <= x < (1 << 64) for x in old_case['arguments'][:5])
            assert type(old_case['arguments'][5]) is bool
            assert old_case['arguments'][5] is (role == 'affine')
            if role == 'affine':
                assert old_case['arguments'][1] in (21203, 32768)
            assert [str(x) for x in old_case['arguments'][:5]] == old_map['arguments_decimal_strings']
            assert old_case['arguments'][5] is old_map['mode_boolean']
            assert str(old_case['expected']['values'][0]) == old_map['expected_u64_decimal_string']
            assert old_case['expected']['status'] == 'returned'
            assert len(old_case['expected']['values']) == 1
            assert type(old_case['expected']['values'][0]) is int
            if ci not in previous_classes:
                cp = whole_map['classes'][ci]['return']
                raw = z.read('extract/' + cp['path'])
                assert len(raw) == cp['bytes'] and digest(raw) == cp['sha256']
                previous_classes[ci] = json.loads(raw)
            assert previous_classes[ci]['cases'][step] == old_case
            assert previous_classes[ci]['mapping'][step] == old_map
            case = copy.deepcopy(old_case)
            case['function'] = 'q13_' + role
            assert case['arguments'] == old_case['arguments'] and case['expected'] == old_case['expected']
            mapping = copy.deepcopy(old_map)
            mapping.update({'role': role, 'role_ordinal': local, 'batch': batch,
                            'case_in_batch': local, 'function': case['function']})
            mapping['previous_batch'] = old_batch
            mapping['previous_case_in_batch'] = old_local
            mapping['core'] = json.loads((OUT / 'CALL_DOMAIN.json').read_bytes())['cores'][role]
            cases.append(case)
            mappings.append(mapping)
            original_bindings.append({'global_case': global_case,
                                      'workload': whole_map['workloads'][old_batch]['workload'],
                                      'complete_class_return': whole_map['classes'][ci]['return']})
        workload = {'schema': 'hepta.hia.agent.workload.v1', 'warmup_iterations': 0,
                    'repetitions': 1, 'cases': cases}
        raw = encoded(workload)
        b64 = base64.b64encode(raw)
        assert len(raw) <= 48444 and len(b64) <= 64592
        assert all(len(encoded(c)) <= 256 for c in cases)
        assert json.loads(raw) == workload and base64.b64decode(b64, validate=True) == raw
        prefix = 'first_workloads/WORKLOAD_%02d' % batch
        wp = save(prefix + '.v2.json', raw)
        bp = save(prefix + '.v2.base64.txt', b64)
        mp = save(prefix + '.MAP.json', encoded(mappings))
        trace = save(prefix + '.SAVED_INPUT_TRACE.json', encoded(original_bindings))
        pins.append({'role': role, 'batch': batch, 'cases': 188, 'workload': wp,
                     'base64': bp, 'mapping': mp, 'saved_input_trace': trace,
                     'native_actuals': 0, 'changed_fields': ['case.function', 'MAP role/batch/local/core metadata']})
result = {'schema': 'ndu.q13.split.first-role-workloads.v2', 'status': 'SAVED_METADATA_COPIED',
          'source_archive': {'path': str(ARCHIVE), 'bytes': ARCHIVE_BYTES, 'sha256': ARCHIVE_SHA},
          'source_map': {'path': 'extract/COMPOSITION_MAP.json', 'bytes': len(whole_map_raw), 'sha256': digest(whole_map_raw)},
          'workloads': pins, 'copied_cases': 376, 'fresh_Core_or_math_or_native_calls': 0,
          'quantizations': 0, 'model_codec_target_calls': 0,
          'mandatory_remaining_gate': 'call_domain.admit_workload is a pre-submit closed-call contract; actual HIA proof/evaluation not obtained',
          'scope': 'Two first-role batches only; all 24 batch materialization will be a separate frozen package'}
save('FIRST_ROLE_WORKLOADS.json', encoded(result))
print(json.dumps({'workloads': pins, 'copied_cases': 376, 'native_calls': 0}, sort_keys=True))
