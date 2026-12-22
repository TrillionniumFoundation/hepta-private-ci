#!/usr/bin/env python3
"""Extract a fixed original round, verify bytes, and transcode saved numbers only.

This is preparation, not a model call, target solve, or scientific replay.
The destination is create-only. No original file is changed.
"""
import hashlib
import json
import pathlib
import struct
import sys
import time
import zipfile

RAW = pathlib.Path('/workspace/scratch/da8d4b2df479/audit/reflected_comparison_v1/RESULTS.zip')
RAW_SIZE = 21510946
RAW_SHA = '68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f'
BASE = pathlib.Path(__file__).resolve().parent
DEST = BASE / 'inputs'


def digest(b):
    return hashlib.sha256(b).hexdigest()


def write_new(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(data)


def main():
    started = time.monotonic()
    raw = RAW.read_bytes()
    assert len(raw) == RAW_SIZE and digest(raw) == RAW_SHA
    assert not DEST.exists(), 'create-only input directory already exists'
    DEST.mkdir()
    sources = [
        'codex-rs/hepta-neuron/src/hcsn_qvi.rs',
        'tools/hcsn/reflected_boundary_20261221/reflected_ops.rs',
        'tools/hcsn/reflected_network_20261221/network.rs',
        'tools/hcsn/reflected_network_20261221/data.rs',
        'tools/hcsn/reflected_comparison_20261221/coordinates.rs',
        'tools/hcsn/reflected_comparison_20261221/direct.rs',
        'tools/hcsn/reflected_comparison_20261221/direct_targets.rs',
    ]
    prefix = 'direct_search/round_00/'
    names = ['inputs/fit_inputs.bin', 'direct_search/INITIAL.f64le']
    names += [prefix + x for x in ['SAMPLES.json', 'ROUND.json', 'BASELINE.csv',
        'direct/TARGETS.json', 'direct/COLLOCATION.json', 'direct/EVIDENCE_ROWS.json',
        'direct/COLLOCATION_ROWS.f64le', 'direct/Q_ROWS.f64le']]
    names += [prefix + f'candidate_{i}/' + name for i in range(8)
              for name in ['PARAMETERS.f64le', 'PREDICTIONS.csv', 'CANDIDATE.json']]
    names += ['provenance/source/BUILD_RECEIPT.json', 'provenance/source/COMPILER_VERSION.txt']
    names += ['provenance/source/' + s for s in sources]
    entries = []
    with zipfile.ZipFile(RAW) as z:
        catalog_raw = z.read('ARTIFACTS.json')
        catalog = json.loads(catalog_raw)
        by_name = {row['path']: row for row in catalog['files']}
        assert len(by_name) == len(catalog['files']) == 2075
        for name in names:
            data = z.read(name)
            original = by_name[name]
            assert len(data) == original['bytes'] and digest(data) == original['sha256'], name
            target = DEST / 'original' / name
            write_new(target, data)
            entries.append({'path': str(target.relative_to(BASE)), 'bytes': len(data),
                            'sha256': digest(data), 'original_member': name})
        samples = json.loads(z.read(prefix + 'SAMPLES.json'))
        targets = json.loads(z.read(prefix + 'direct/TARGETS.json'))['examples']
        collocation = json.loads(z.read(prefix + 'direct/COLLOCATION.json'))['examples']
        assert len(samples) == len(targets) == len(collocation) == 32
        sample_bytes = bytearray()
        delta_bytes = bytearray()
        for i, (sample, target, forced) in enumerate(zip(samples, targets, collocation)):
            assert sample['sample'] == (37 * i + 17) % 1000
            assert target['position'] == forced['position'] == i
            assert target['label'] == sample['label'] and target['stage'] == 'complete'
            assert target['adjusted_target'] == forced['target_displacement']
            sample_bytes += struct.pack('<II', sample['sample'], sample['label'])
            for value in target['adjusted_target']:
                delta_bytes += struct.pack('<d', value)
        for name, data, parent in [
            ('samples.u32le', sample_bytes, prefix + 'SAMPLES.json'),
            ('adjusted_targets.f64le', delta_bytes, prefix + 'direct/TARGETS.json')]:
            target = DEST / 'derived' / name
            write_new(target, data)
            entries.append({'path': str(target.relative_to(BASE)), 'bytes': len(data),
                            'sha256': digest(data), 'original_member': parent,
                            'transformation': 'JSON scalar parse then exact little-endian encoding; no arithmetic'})
        for i in range(8):
            record = json.loads(z.read(prefix + f'candidate_{i}/CANDIDATE.json'))
            assert record['index'] == i and record['status'] == 'evaluated'
            assert record['frozen134'] is True
    receipt = {
        'schema': 'hepta.upper32.population-observation.round0.input-manifest.v1',
        'experiment_id': 'upper32-native-population-round0-d01ae8c518bc-v1',
        'status': 'prepared_only_no_model_calls',
        'raw': {'path': str(RAW), 'bytes': RAW_SIZE, 'sha256': RAW_SHA,
                'artifact_catalog_sha256': digest(catalog_raw)},
        'source_commit': '9ea7e0641c721818e683bd2eaa4535f0f1f848e5',
        'round': 0, 'candidate_indices': list(range(8)), 'samples': samples,
        'files': entries, 'scientific_calls': 0, 'training_updates': 0,
        'preparation_wall_seconds': time.monotonic() - started,
    }
    write_new(BASE / 'INPUT_MANIFEST.json', (json.dumps(receipt, indent=2, ensure_ascii=False) + '\n').encode())
    print(json.dumps({'status': receipt['status'], 'files': len(entries), 'input_bytes': sum(x['bytes'] for x in entries),
                      'manifest_sha256': digest((BASE / 'INPUT_MANIFEST.json').read_bytes())}))


if __name__ == '__main__':
    main()
