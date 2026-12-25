"""Read only the completed v1 attempt and original parameter-group metadata."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import time
import zipfile


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def inspect(study, parameter_file):
    cpu, wall = time.process_time(), time.perf_counter()
    study, parameter_file = Path(study), Path(parameter_file)
    work = study / 'run_local_v1' / 'work'
    summary = json.loads((work / 'SUMMARY.json').read_bytes())
    dispatch = json.loads((work / 'DISPATCH.json').read_bytes())
    entries, parts = {}, []
    for index in range(14):
        path = work / ('EVIDENCE_' + str(index).zfill(2) + '.zip')
        raw = path.read_bytes()
        expected = summary['evidence']['parts'][index]
        assert pin(raw) == {key: expected[key] for key in ('bytes', 'sha256')}
        with zipfile.ZipFile(path) as archive:
            manifest = json.loads(archive.read('MANIFEST.json'))
            names = archive.namelist()
            assert len(names) == len(set(names))
            assert set(names) == {row['name'] for row in manifest['entries']} | {'MANIFEST.json'}
            for row in manifest['entries']:
                assert pin(archive.read(row['name'])) == {key: row[key] for key in ('bytes', 'sha256')}
                assert row['name'] not in entries
                entries[row['name']] = dict(part=index, **row)
        parts.append({'file': path.name, **pin(raw)})
    assert entries == {row['name']: row for row in summary['evidence']['entries']}
    with zipfile.ZipFile(work / 'EVIDENCE_13.zip') as archive:
        result_raw = archive.read('RESULT.json')
        result = json.loads(result_raw)
    with zipfile.ZipFile(work / 'EVIDENCE_00.zip') as archive:
        synthetic = json.loads(archive.read('SYNTHETIC_QUALIFICATION.json'))['document']
    assert summary['completed'] is result['completed'] is dispatch['scientific_completed'] is False
    assert synthetic['passed'] is True and len(synthetic['fixtures']) == 4
    assert summary['input_counts'] == {'input_files_hash_verified': 9}
    assert summary['profiles'] == [] and summary['phase'] == 'ORIGINAL_INPUT_VALIDATION'
    program_raw = (study / 'inputs' / 'PROGRAM.private.json').read_bytes()
    program = json.loads(program_raw)
    parameters = parameter_file.read_bytes()
    assert pin(parameters) == {key: program['parameters'][key] for key in ('bytes', 'sha256')}
    magic, scalar_count, bits = struct.unpack_from('<8sII', parameters)
    assert magic == b'HPTFCQ48' and bits == 48 and len(parameters) == 16 + scalar_count * 16
    group_id = program['cost']
    assert type(group_id) is int and group_id == 6
    group = program['groups'][group_id]
    assert group == {'kind': 'cost', 'offset': 6534, 'scalars': 1, 'shape': [1]}
    assert program['scale'] == 1 << bits
    endpoints = struct.unpack_from('<qq', parameters, 16 + 16 * group['offset'])
    scale = 1 << bits
    assert endpoints == (scale // 100, (scale + 99) // 100)
    return {'schema': 'joint-law-history-v1-complete-failure-audit',
        'all_14_parts_and_all_members_verified': True, 'entry_count': len(entries), 'parts': parts,
        'source_schema_error': {'PROGRAM_pin': pin(program_raw), 'PROGRAM_cost_is_group_id': group_id,
            'referenced_group': group, 'incorrect_v1_guard': 'Fraction(program[cost]) == Fraction(1,100)',
            'actual_parameter_source_pin': pin(parameters), 'parameter_header_bytes': 16,
            'cost_Q48_pair': list(endpoints), 'exact_research_cost': '1/100',
            'Q48_pair_is_exact_floor_and_ceil_of_research_cost': True},
        'synthetic_qualification': {'passed': True, 'fixtures': 4, 'line_families': synthetic['line_families']},
        'actual_value_DP': 0, 'Actor_calls': 0, 'actual_component_PMFS': 0, 'new_worlds': 0, 'new_gradients': 0,
        'all_failure_flags_false_completion': True, 'result_pin': pin(result_raw),
        'interpretation': 'Schema guard failure before primary graph loading; not mathematical negative evidence. No scientific retry of v1.',
        'read_only_scalar_inspection': {'parameter_scalars_decoded': 1, 'DP_or_model_calls': 0,
            'earlier_ad_hoc_offset_check': 'Rejected because it omitted the 16-byte Q48 file header; no scientific replay or data mutation.'},
        'audit_CPU_seconds': time.process_time() - cpu, 'audit_wall_seconds': time.perf_counter() - wall}


if __name__ == '__main__':
    output = inspect(sys.argv[1], sys.argv[2])
    path = Path(sys.argv[1]) / 'COMPLETE_FAILURE_AUDIT.json'
    raw = (json.dumps(output, ensure_ascii=False, indent=2) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(raw)
    print(json.dumps({'file': str(path), **pin(raw), 'new_DP': 0}))
