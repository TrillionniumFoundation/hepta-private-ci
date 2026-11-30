"""Reconstruct exact sampled training prefixes and directly compiled predictions from corpus bytes."""
import argparse
import hashlib
import json
import statistics
from pathlib import Path

import numpy as np


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def verify(data, experiment):
    manifest = json.loads((experiment.parent / 'manifest.json').read_text())['partitions']
    source = {}
    for split in ('train', 'validation', 'test'):
        payload = (data / f'{split}.bytes').read_bytes()
        assert digest(payload) == manifest[split]['stream_sha256']
        source[split] = np.frombuffer(payload, dtype=np.uint8)
    cohorts = json.loads((experiment / 'quality-results.json').read_text())['rows']
    report = []
    for seed in (38071, 38113, 38287):
        direct, bp = [next(r for r in cohorts if r['arm'] == arm and r['seed'] == seed) for arm in ('direct', 'bp')]
        generator = np.random.default_rng(seed)
        windows = (len(source['train']) - 1) // 21
        ids = generator.integers(0, windows, size=(256, 32))
        for row in (direct, bp):
            used = ids[:row['step']].astype('<i8')
            assert digest(used.tobytes()) == row['prefix_sha256']
            assert row['targets'] == used.size * 21 and row['met_validation_gate']
        assert bp['checkpoints'][-1][1] <= direct['validation_bpb'] and all(item[1] > direct['validation_bpb'] for item in bp['checkpoints'][:-1])
        positions = ids.reshape(-1, 1) * 21 + np.arange(21, dtype=np.int64)
        train = source['train']
        keys = 256 * train[positions].astype(np.int32) + train[positions + 1]
        count = np.bincount(keys.ravel(), minlength=65536).reshape(256, 256)
        information = -np.log2((count + 0.5) / (count.sum(axis=1, keepdims=True) + 128))
        errors = {}
        for split, key in (('validation', 'validation_bpb'), ('test', 'independent_test_bpb')):
            stream = source[split]
            n = (len(stream) - 1) // 21
            # Reconstruct the Torch CPU linspace from its nearer endpoint with a float32 stride.
            i = np.arange(512)
            stride = float(np.float32(n - 1) / np.float32(511))
            grid = np.where(i < 256, i * stride, (n - 1) - (511 - i) * stride)
            positions = grid.astype(np.float32).round().astype(int)[:, None] * 21 + np.arange(21, dtype=int)
            score = information[stream[positions], stream[positions + 1]].mean()
            errors[split] = float(abs(score - direct[key]))
            assert errors[split] < 5e-6, (split, score, direct[key])
        report.append(dict(seed=seed, prefix_checks=2, scores_abs_error=errors, cold_speedup=bp['cold_seconds'] / direct['cold_seconds'], test_bp_minus_direct=bp['independent_test_bpb'] - direct['independent_test_bpb']))
    return dict(seeds=report, median_paired_cold_speedup=statistics.median(r['cold_speedup'] for r in report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('data', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.data, Path(__file__).resolve().parent), indent=2))
