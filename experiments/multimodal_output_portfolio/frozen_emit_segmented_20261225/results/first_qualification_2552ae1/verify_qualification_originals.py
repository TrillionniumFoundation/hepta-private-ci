"""Independently inspect retained bytes; do not import or execute model code."""
from pathlib import Path
import ast
import hashlib
import io
import json
import math
import struct
import zipfile

ROOT = Path('/tmp/hepta_theory_29c21622cfa1/frozen_emit_continuation_2552ae1_20261225')
ARCHIVE = ROOT / 'qualification_attempt1/frozen_emit_continuation.original.zip'
EXPECTED = 'f7f0b9b428b59f52ff975fcedafdfe684f40b5c046e58bfd8ca8ca3a27839535'


def npy(raw):
    assert raw[:6] == b'\x93NUMPY'
    major, minor = raw[6:8]
    assert major in (1, 2, 3) and minor == 0
    if major == 1:
        length, offset = struct.unpack('<H', raw[8:10])[0], 10
    else:
        length, offset = struct.unpack('<I', raw[8:12])[0], 12
    header = ast.literal_eval(raw[offset:offset + length].decode('latin1' if major < 3 else 'utf8'))
    return header, raw[offset + length:]


def compare_npz(left, right):
    arrays = scalars = 0
    with zipfile.ZipFile(io.BytesIO(left)) as a, zipfile.ZipFile(io.BytesIO(right)) as b:
        assert set(a.namelist()) == set(b.namelist())
        for name in a.namelist():
            ah, av = npy(a.read(name))
            bh, bv = npy(b.read(name))
            assert ah == bh and av == bv
            arrays += 1
            scalars += math.prod(ah['shape'])
    return arrays, scalars


def main():
    assert hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() == EXPECTED
    with zipfile.ZipFile(ARCHIVE) as z:
        assert z.testzip() is None
        manifest = json.loads(z.read('OUTER_FILE_MANIFEST.json'))
        assert set(z.namelist()) == set(manifest['files']) | {'OUTER_FILE_MANIFEST.json'}
        for name, row in manifest['files'].items():
            raw = z.read(name)
            assert len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256']
        arrays, scalars = compare_npz(
            z.read('results/real_cache_source/anchor_full_tree/full_tree.npz'),
            z.read('results/real_cache_source/resumed_same_parameters/full_tree.npz'),
        )
        assert (arrays, scalars) == (156, 19827)
        legacy = json.loads(z.read('results/fixture_original_continuous/TRAINING_SEAL.json'))
        final = json.loads(z.read('results/fixture_segment08/CONTINUATION_STATE.json'))
        clean = lambda rows: [{k: v for k, v in row.items() if k != 'wall_seconds'} for row in rows]
        assert clean(legacy['history']) == clean(final['history'])
        assert legacy['fit_final'] == final['current_metrics']
        operations = json.loads(z.read('results/fixture_original_continuous/OPERATION_RECORDS.json'))
        assert operations == final['operations'] and len(operations) == 131
        assert final['updates'] == final['iterations'] == 32
        models, parameter_arrays = 0, 0
        for row in legacy['candidates']:
            if row['kind'] == 'static_emit_bypass':
                continue
            name = row['name']
            record, owner = final['records'][name], final['record_owners'][name]
            left = 'results/fixture_original_continuous/' + row['checkpoint']['directory'] + '/model.npz'
            right = f'results/fixture_segment{owner:02d}/' + record['directory'] + '/model.npz'
            count, _ = compare_npz(z.read(left), z.read(right))
            assert count == 9
            models += 1
            parameter_arrays += count
        assert models == 5
        first, segmented = {}, {}
        for name in z.namelist():
            if '/iteration' not in name or not name.endswith('/decision.json'):
                continue
            if name.startswith('results/fixture_original_continuous/'):
                first[name.split('/', 2)[2]] = json.loads(z.read(name))
            elif name.startswith('results/fixture_segment'):
                key = name.split('/', 2)[2]
                assert key not in segmented
                segmented[key] = json.loads(z.read(name))
        assert first == segmented and len(first) == 98
        stopped = json.loads(z.read('results/STOPPED_BOUNDARY_CHECKS.json'))
        assert stopped['current_assessment_id'] == 1
        assert stopped['last_paid_assessment_id'] == 13
        assert stopped['paid_assessments_retained'] == 14
        assert stopped['zero_after_rejection']['candidate_calls'] == 1
        output = {
            'schema': 'hepta.frozen-emit.root-retained-qualification-readback.v1',
            'status': 'passed', 'archive_sha256': EXPECTED,
            'archive_payloads_verified': len(manifest['files']),
            'actual_cache_arrays_compared': arrays, 'actual_cache_scalars_compared': scalars,
            'full_parameter_checkpoints_compared': models, 'parameter_arrays_compared': parameter_arrays,
            'fixture_history_updates_compared': 32, 'fixture_operations_compared': len(operations),
            'fixture_trial_decisions_compared': len(first),
            'stopped_boundary_ids_and_cost_records_read': True,
            'model_imports_or_calls': 0, 'scientific_reexecution': False,
            'scope': 'Raw retained NPY headers and data bytes, canonical history excluding wall time, calls and decisions; no qualification or model rerun.',
        }
    destination = Path(__file__).with_name('ROOT_QUALIFICATION_READBACK.json')
    destination.write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps(output))


if __name__ == '__main__':
    main()
