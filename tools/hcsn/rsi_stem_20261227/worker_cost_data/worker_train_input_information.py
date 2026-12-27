"""TRAIN-only empirical information diagnostic for the frozen worker dataset.

Only rows in train_indices are deserialized from any feature/label member.
Non-TRAIN target bytes can be traversed by ZIP decompression/seek, but are never
interpreted as numerical labels, retained, used, or printed. No model is run.
"""
from pathlib import Path
import hashlib
import json
import math
import os
import zipfile

import numpy as np

DATASET = Path('/home/alex/hcsn_stem49878/rsi_worker_cost/hepta_worker_cost_v1.npz')
EXPECTED_SHA256 = 'cefbf1043cd34b9a2b269b6039197a98eacfd98f6b381f5e55cbb56f91148405'
OUTPUT = DATASET.parent / 'worker_train_input_information_v1.json'
access_log = []


def file_sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1048576), b''):
            h.update(chunk)
    return h.hexdigest()


def header(f):
    version = np.lib.format.read_magic(f)
    if version == (1, 0):
        shape, fortran, dtype = np.lib.format.read_array_header_1_0(f)
    elif version == (2, 0):
        shape, fortran, dtype = np.lib.format.read_array_header_2_0(f)
    else:
        raise ValueError('Unsupported .npy header version')
    if fortran or dtype.hasobject:
        raise ValueError('Only non-object C-order arrays are accepted')
    return shape, dtype


def read_indices(z):
    with z.open('train_indices.npy') as f:
        shape, dtype = header(f)
        assert len(shape) == 1 and dtype.kind in 'iu'
        b = f.read(shape[0] * dtype.itemsize)
        assert len(b) == shape[0] * dtype.itemsize
        out = np.frombuffer(b, dtype=dtype).copy()
    assert len(out) and np.all(out[1:] > out[:-1]) and out[0] >= 0
    access_log.append({'member': 'train_indices.npy', 'rows_decoded': len(out),
                       'scope': 'all entries designate TRAIN rows only'})
    return out


def read_train_rows(z, name, indices):
    """Read contiguous selected blocks; never deserialize excluded rows."""
    with z.open(name + '.npy') as f:
        shape, dtype = header(f)
        assert len(shape) >= 1 and indices[-1] < shape[0]
        elements = math.prod(shape[1:]) if len(shape) > 1 else 1
        stride = elements * dtype.itemsize
        data_start = f.tell()
        out = np.empty((len(indices),) + shape[1:], dtype=dtype)
        boundaries = np.flatnonzero(np.diff(indices) != 1) + 1
        begins = np.r_[0, boundaries]
        ends = np.r_[boundaries, len(indices)]
        for a, b in zip(begins, ends):
            f.seek(data_start + int(indices[a]) * stride)
            raw = f.read(int(b - a) * stride)
            assert len(raw) == int(b - a) * stride
            out[a:b] = np.frombuffer(raw, dtype=dtype).reshape((b - a,) + shape[1:])
    access_log.append({'member': name + '.npy', 'rows_decoded': len(indices),
                       'scope': 'TRAIN indices only'})
    return out


def entropy_sum(positives, counts):
    positives = positives.astype(np.float64)
    counts = counts.astype(np.float64)
    negatives = counts - positives
    a = positives > 0
    b = negatives > 0
    return float(-np.sum(positives[a] * np.log(positives[a] / counts[a]))
                 - np.sum(negatives[b] * np.log(negatives[b] / counts[b])))


def information(x, y, b):
    unique, inverse, counts = np.unique(x, axis=0, return_inverse=True, return_counts=True)
    n = len(x)
    groups = len(unique)
    log_sums = np.bincount(inverse, weights=y, minlength=groups)
    means = log_sums / counts
    p_counts = np.bincount(inverse, weights=b, minlength=groups)
    rates = p_counts / counts
    residual = y - means[inverse]
    b_residual = b - rates[inverse]
    sse = float(residual @ residual)
    brier_sum = float(b_residual @ b_residual)
    brier_from_counts = float(np.sum(p_counts * (counts - p_counts) / counts))
    assert np.isclose(brier_sum, brier_from_counts, rtol=1e-12, atol=1e-10)
    ce_sum = entropy_sum(p_counts, counts)
    hist_sizes, hist_groups = np.unique(counts, return_counts=True)
    repeat_bins = [(1, 1), (2, 5), (6, 10), (11, 100), (101, 1000), (1001, n)]
    bins = []
    for lo, hi in repeat_bins:
        keep = (counts >= lo) & (counts <= hi)
        bins.append({'size_min': lo, 'size_max': hi, 'groups': int(keep.sum()),
                     'rows': int(counts[keep].sum())})
    mixed = (p_counts > 0) & (p_counts < counts)
    result = {
        'input_dtype': str(x.dtype), 'input_width': x.shape[1], 'training_rows': n,
        'unique_input_vectors': groups,
        'rows_above_one_per_input_vector': n - groups,
        'duplicate_excess_fraction': (n - groups) / n,
        'singleton_input_vectors': int(np.sum(counts == 1)),
        'repeated_input_vectors': int(np.sum(counts > 1)),
        'rows_in_repeated_input_vectors': int(np.sum(counts[counts > 1])),
        'max_input_group_rows': int(counts.max()),
        'largest_group_row_counts_only': sorted(map(int, counts), reverse=True)[:10],
        'group_size_histogram': [
            {'rows_per_group': int(k), 'input_groups': int(v), 'total_rows': int(k * v)}
            for k, v in zip(hist_sizes, hist_groups)],
        'group_size_bins': bins,
        'elapsed_log1p_seconds': {
            'training_empirical_minimum_sse': sse,
            'training_empirical_minimum_mse': sse / n,
            'training_empirical_minimum_rmse': math.sqrt(sse / n),
            'optimum': 'mean log1p(duration_ms / 1000) within exact same-input group'},
        'exit_nonzero_brier': {'training_empirical_minimum_sum': brier_sum,
                               'training_empirical_minimum_mean': brier_sum / n,
                               'optimum': 'empirical nonzero-exit fraction in exact same-input group'},
        'exit_nonzero_cross_entropy_nats': {
            'training_empirical_minimum_sum': ce_sum,
            'training_empirical_minimum_mean': ce_sum / n,
            'probability_domain': '[0, 1], with 0*log(0)=0 convention; pure groups may require infinite sigmoid logits'},
        'failure_group_mixture': {
            'all_zero_exit_groups': int(np.sum(p_counts == 0)),
            'all_nonzero_exit_groups': int(np.sum(p_counts == counts)),
            'mixed_groups': int(mixed.sum()), 'rows_in_mixed_groups': int(counts[mixed].sum())}
    }
    return result, inverse


def main():
    sha = file_sha256(DATASET)
    assert sha == EXPECTED_SHA256
    with zipfile.ZipFile(DATASET) as z:
        ix = read_indices(z)
        raw = read_train_rows(z, 'features_raw', ix)
        fixed = read_train_rows(z, 'features_fixed', ix)
        mask = read_train_rows(z, 'feature_mask', ix)
        split = read_train_rows(z, 'split_id', ix)
        dm = read_train_rows(z, 'duration_mask', ix)
        bm = read_train_rows(z, 'exit_nonzero_mask', ix)
        duration = read_train_rows(z, 'duration_ms', ix)
        binary = read_train_rows(z, 'exit_nonzero', ix).astype(np.float64)
    assert raw.shape == fixed.shape == mask.shape == (len(ix), 16)
    assert np.all(split == 0) and dm.all() and bm.all()
    assert np.isfinite(duration).all() and (duration >= 0).all()
    assert np.isin(binary, [0., 1.]).all()
    assert np.isfinite(raw).all() and np.isfinite(fixed).all()
    assert np.array_equal(mask[:, 8:12], raw[:, 12:16].astype(bool))
    assert np.all(mask[:, :8]) and np.all(mask[:, 12:])
    y = np.log1p(duration / 1000.)
    raw_info, ri = information(raw, y, binary)
    fixed_info, fi = information(fixed, y, binary)
    pair_count = len(np.unique(np.stack([ri, fi], axis=1), axis=0))
    same_partitions = (pair_count == raw_info['unique_input_vectors']
                       == fixed_info['unique_input_vectors'])
    p = float(binary.mean())
    constant_residual = y - y.mean()
    constant_sse = float(constant_residual @ constant_residual)
    constant_brier = float(np.mean((binary - p) ** 2))
    constant_ce = entropy_sum(np.array([binary.sum()]), np.array([len(binary)])) / len(binary)
    result = {
        'schema_version': 'worker-train-input-information-v1',
        'source_dataset_path': str(DATASET), 'source_dataset_sha256': sha,
        'script_sha256': file_sha256(Path(__file__)),
        'train_indices_sha256': hashlib.sha256(ix.tobytes(order='C')).hexdigest(),
        'split': 'TRAIN only', 'training_rows': len(ix),
        'training_nonzero_exit_count': int(binary.sum()), 'training_nonzero_exit_rate': p,
        'development_or_test_indices_opened': False,
        'development_or_test_label_values_deserialized_or_used': False,
        'aggregate_only_output': True,
        'data_access': access_log,
        'target_contract': {
            'elapsed': 'log1p(supervisor elapsed milliseconds / 1000); authoritative uncensored observations only',
            'binary': 'nonzero exit conditional on authoritative, durable, uncensored completion; not task utility'},
        'raw_input': raw_info, 'fixed_input': fixed_info,
        'raw_and_fixed_have_identical_training_group_partition': same_partitions,
        'feature_mask_is_encoded_in_presence_columns': True,
        'constant_training_predictor': {
            'log_target_mean': float(y.mean()), 'log_duration_sse': constant_sse,
            'log_duration_mse': constant_sse / len(y),
            'exit_probability': p, 'exit_brier_mean': constant_brier,
            'exit_cross_entropy_nats_mean': constant_ce},
        'fixed_input_empirical_reducible_fraction_vs_constant': {
            'squared_log_duration': 1 - fixed_info['elapsed_log1p_seconds']['training_empirical_minimum_sse'] / constant_sse,
            'brier': 1 - fixed_info['exit_nonzero_brier']['training_empirical_minimum_mean'] / constant_brier,
            'cross_entropy_nats': 1 - fixed_info['exit_nonzero_cross_entropy_nats']['training_empirical_minimum_mean'] / constant_ce},
        'interpretation': 'Finite TRAIN-sample optimum over arbitrary deterministic T=1 functions of these exact 16 inputs only. Not Bayes noise, not a population/generalization lower bound, not a trained-model result.',
        'presence_field_correction': 'Presence means the archived request field contains a valid value. In particular nice can be defaulted to 0 by the producer, so presence does not prove the user explicitly supplied it.',
        'group_weighting_contract': 'Each physical TRAIN execution retains weight one. Equal-input means must carry group counts in squared-error training; equal weight per unique input changes the empirical objective. Binary cross-entropy can aggregate binomial positive and negative counts.'
    }
    payload = (json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode()
    fd = os.open(OUTPUT, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(payload)
    print(json.dumps({'output': str(OUTPUT), 'bytes': len(payload),
                      'sha256': hashlib.sha256(payload).hexdigest(), 'result': result}, ensure_ascii=False))


if __name__ == '__main__':
    main()
