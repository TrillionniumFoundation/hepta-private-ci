#!/usr/bin/env python3
"""Read back frozen inputs and saved outputs; no transfer operator is evaluated."""
from pathlib import Path
import hashlib
import json
import time
import numpy as np

ROOT = Path('/tmp/hepta-upper32-zero-mass-block-run-d01ae8c518bc-v1')
OUT = ROOT / 'execution-v1'


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def dist(x):
    x = np.asarray(x, dtype=np.float64).reshape(-1)
    if not np.isfinite(x).all():
        raise ValueError('nonfinite saved aggregate')
    return {'count': int(x.size), 'minimum': float(x.min()),
            'median': float(np.median(x)), 'mean': float(x.mean()),
            'p95': float(np.quantile(x, .95)), 'maximum': float(x.max())}


def main():
    start = time.perf_counter()
    cpu = time.process_time()
    freeze = json.loads((ROOT / 'FREEZE.json').read_text())
    assert digest(ROOT / 'FREEZE.json') == '4739b80231e80fc6e564a3f2d2a0eb7bebc828edc5fe3a43726ae9e3bf33548c'
    pins = []
    for section in ('files', 'inputs'):
        for entry in freeze[section]:
            p = Path(entry['path']) if entry.get('absolute', False) else ROOT / entry['path']
            actual = {'path': str(p), 'bytes': p.stat().st_size, 'sha256': digest(p)}
            assert actual['bytes'] == entry['bytes'] and actual['sha256'] == entry['sha256'], actual
            pins.append(actual)
    manifest = json.loads((OUT / 'OUTPUT_MANIFEST.json').read_text())
    assert len(manifest['files']) == 15
    assert {p.name for p in OUT.iterdir()} == {e['path'] for e in manifest['files']} | {'OUTPUT_MANIFEST.json'}
    output_pins = []
    for e in manifest['files']:
        p = OUT / e['path']
        actual = {'path': e['path'], 'bytes': p.stat().st_size, 'sha256': digest(p)}
        assert actual['bytes'] == e['bytes'] and actual['sha256'] == e['sha256'], actual
        output_pins.append(actual)
    shapes = json.loads((ROOT / 'OUTPUT_SHAPES.json').read_text())
    arrays = []
    saved = []
    raw_bytes = 0
    for name in ['reference.npz'] + [f'candidate_{i:02d}.npz' for i in range(8)]:
        expected = shapes['reference_npz' if name == 'reference.npz' else 'each_candidate_npz']
        with np.load(OUT / name, allow_pickle=False) as z:
            assert set(z.files) == set(expected), name
            data = {}
            for key, spec in expected.items():
                value = z[key]
                assert list(value.shape) == spec['shape'], (name, key, value.shape)
                assert value.dtype.str == spec['dtype'], (name, key, value.dtype.str)
                assert value.nbytes == spec['array_data_bytes'], (name, key)
                if value.dtype.kind == 'f':
                    assert np.isfinite(value).all(), (name, key)
                raw_bytes += value.nbytes
                arrays.append({'file': name, 'key': key, 'shape': list(value.shape),
                               'dtype': value.dtype.str, 'bytes': value.nbytes})
                data[key] = value
            if name != 'reference.npz':
                assert int(data['candidate_id']) == len(saved)
                assert np.array_equal(data['boundary_valid'],
                                      np.array([[1,1,1,1,1],[1,1,1,0,0],[1,1,0,0,0]], dtype=bool))
                # Saved 80-step control: zero initial error makes the multipliers immaterial.
                assert np.array_equal(data['bounds_e'][0, 2], data['bounds_e'][1, 2])
                saved.append(data)
            else:
                reference = data
    assert raw_bytes == shapes['total_array_data_bytes'] == 38511204
    report = json.loads((OUT / 'REPORT.json').read_text())
    checks = json.loads((OUT / 'CHECKS.json').read_text())
    launch = json.loads((ROOT / 'LAUNCH_RESULT.json').read_text())
    assert report['complete'] and report['passed_consistency']
    assert len(checks) == report['check_count'] == 972 and all(c['passed'] for c in checks)
    assert report['failed_checks'] == [] and report['errors'] == []
    assert json.loads((OUT / 'ERRORS.json').read_text()) == []
    assert launch['exit_code'] == 0 and not launch['timed_out'] and launch['retries'] == 0
    assert digest(ROOT / 'STDOUT.txt') == launch['stdout_sha256']
    assert digest(ROOT / 'STDERR.txt') == launch['stderr_sha256']
    assert report['counts']['total_sparse_vector_actions'] == 9856000
    assert report['counts']['total_dense_matrix_vector_actions'] == 15232
    assert report['counts']['column_pairs'] == 9096192
    assert report['counts']['pair_l1_norms'] == 18192384
    intervals = reference['intervals'].tolist()
    pooled_intervals = []
    for i, interval in enumerate(intervals):
        values = np.concatenate([d['delta'][1, i].reshape(-1) for d in saved])
        pooled_intervals.append({'interval': interval, 'delta_projected': dist(values),
                                 'one_minus_delta': dist(1.0 - values),
                                 'binary64_less_than_one': int(np.count_nonzero(values < 1)),
                                 'reference_delta_projected': dist(reference['delta'][1, i])})
    pooled_partitions = []
    final_indices = (4, 2, 1)
    for p, length in enumerate((25, 40, 80)):
        i = final_indices[p]
        mix = np.concatenate([d['bounds_e'][0, p, i].reshape(-1) for d in saved])
        no = np.concatenate([d['bounds_e'][1, p, i].reshape(-1) for d in saved])
        assert (no > 0).all()
        # These are reductions of already saved recurrence outputs, not new recurrences.
        pooled_partitions.append({'block_length': length, 'final_mix': dist(mix),
                                  'final_no_contraction': dist(no),
                                  'mix_to_no_contraction': dist(mix / no),
                                  'relative_reduction': dist(1.0 - mix / no),
                                  'absolute_reduction': dist(no - mix)})
    maxima = {'saved_block_residual_l1': max(float(np.abs(d['block_residual']).sum(axis=-1).max()) for d in saved),
              'matrix_mass_defect': max(float(d['maximum_column_mass_defect'].max()) for d in saved),
              'projected_matrix_mass_defect': max(float(d['maximum_projected_column_mass_defect'].max()) for d in saved),
              'ordered_composition_error_l1': max(float(d['composition_error_l1'].max()) for d in saved)}
    result = {'schema': 'hepta.zero-mass-block.saved-output-readback.v1',
              'experiment_id': report['experiment_id'],
              'scope': 'Integrity and descriptive reductions of saved arrays only; zero model, law, transfer, pair-norm or recurrence reevaluations.',
              'verified_frozen_file_count': len(freeze['files']), 'verified_input_count': len(freeze['inputs']),
              'verified_output_manifest_entries': len(output_pins), 'verified_npz_count': 9,
              'verified_array_count': len(arrays), 'verified_raw_array_bytes': raw_bytes,
              'all_checks_passed': True, 'source_and_input_pins': pins, 'output_pins': output_pins,
              'array_inventory': arrays, 'pooled_intervals': pooled_intervals,
              'pooled_partitions': pooled_partitions, 'maxima': maxima,
              'core_cost': {'wall_seconds': report['wall_seconds'], 'cpu_seconds': report['cpu_seconds']},
              'outer_cost': launch, 'readback_wall_seconds': time.perf_counter() - start,
              'readback_cpu_seconds': time.process_time() - cpu}
    target = ROOT / 'POST_RUN_READBACK.json'
    with target.open('x') as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write('\n')
    print(json.dumps({'path': str(target), 'bytes': target.stat().st_size, 'sha256': digest(target),
                      'array_count': len(arrays), 'raw_array_bytes': raw_bytes,
                      'all_checks_passed': True, 'pooled_intervals': pooled_intervals,
                      'pooled_partitions': pooled_partitions, 'maxima': maxima}, ensure_ascii=False))


if __name__ == '__main__':
    main()
