"""New two-address overwrite streams; hidden kind metadata is evaluation-only."""

import hashlib
import numpy as np


def _raw(rng, count, length, lo, hi, nuisance, contract):
    x = np.empty((count, length, 32), dtype=np.float32)
    magnitude = rng.integers(lo, hi + 1, size=(count, length), dtype=np.int32)
    sign = rng.choice(np.asarray([-1, 1], dtype=np.int32), size=(count, length))
    x[:, :, 0] = (magnitude * sign).astype(np.float32) / 4096
    address = rng.integers(0, 2, size=(count, length))
    x[:, :, 1:3] = np.eye(2, dtype=np.float32)[address]
    spread = .2 if nuisance == 'training_uniform' else .8
    x[:, :, 6:] = rng.uniform(-spread, spread, (count, length, 26)).astype(np.float32)
    if nuisance == 'correlated_bursts':
        common = rng.uniform(-.6, .6, (count, 1, 26)).astype(np.float32)
        x[:, :, 6:] = np.clip(.25 * x[:, :, 6:] + common, -.95, .95)
    jitter = contract['code_jitter']
    x[:, :, 3:6] = (np.asarray(contract['hold_code'], dtype=np.float32)
                    + rng.uniform(-jitter, jitter, (count, length, 3)))
    return x


def _mark(rng, x, row, position, kind, contract):
    code = contract['write_code' if kind == 1 else 'query_code']
    x[row, position, 3:6] = np.asarray(code, dtype=np.float32) + rng.uniform(
        -contract['code_jitter'], contract['code_jitter'], 3)


def _writes(rng, x, row, prefix_length, count, kind, contract):
    positions = np.sort(rng.choice(prefix_length, count, replace=False))
    first_addresses = rng.permutation(2)
    for j, position in enumerate(positions):
        if j < 2:
            x[row, position, 1:3] = np.eye(2, dtype=np.float32)[first_addresses[j]]
        kind[row, position] = 1
        _mark(rng, x, row, position, 1, contract)
    return positions


def _target(x, row, positions, query_position):
    memory = np.zeros(2, dtype=np.float32)
    for t in positions:
        memory[int(np.argmax(x[row, t, 1:3]))] = x[row, t, 0]
    return memory[int(np.argmax(x[row, query_position, 1:3]))]


def training_stream(plan):
    p, c = plan['training'], plan['input_contract']
    rng = np.random.Generator(np.random.PCG64(p['seed']))
    count, maximum = p['episodes'], p['length_max']
    lengths = rng.integers(p['length_min'], maximum + 1, count)
    x = _raw(rng, count, maximum, p['payload_abs_q12_min'], p['payload_abs_q12_max'],
             'training_uniform', c)
    kind = np.zeros((count, maximum), dtype=np.int8)
    y = np.empty(count, dtype=np.float32)
    for row, length in enumerate(lengths):
        n = int(rng.integers(p['writes_min'], p['writes_max'] + 1))
        positions = _writes(rng, x, row, int(length - 1), n, kind, c)
        kind[row, length - 1] = 2
        _mark(rng, x, row, int(length - 1), 2, c)
        y[row] = _target(x, row, positions, int(length - 1))
        x[row, length:] = 0
        kind[row, length:] = -1
    return x, lengths, y, kind


def fresh_stream(plan, profile):
    """Call only after training artifact seal; no hidden metadata enters fitting."""
    c = plan['input_contract']
    rng = np.random.Generator(np.random.PCG64(profile['seed']))
    count, prefix = profile['episodes'], profile['prefix_length']
    length = prefix + max(profile['gaps']) + 1
    x = _raw(rng, count, length, profile['payload_abs_q12_min'],
             profile['payload_abs_q12_max'], profile['nuisance'], c)
    kind = np.zeros((count, length), dtype=np.int8)
    y = np.empty(count, dtype=np.float32)
    for row in range(count):
        n = int(rng.integers(profile['writes_min'], profile['writes_max'] + 1))
        positions = _writes(rng, x, row, prefix, n, kind, c)
        kind[row, -1] = 2
        _mark(rng, x, row, length - 1, 2, c)
        y[row] = _target(x, row, positions, length - 1)
    corrupted = (rng.random(kind.shape) < profile['false_write_marker_probability']) & (kind == 0)
    if corrupted.any():
        x[:, :, 3:6][corrupted] = (np.asarray(c['write_code'], dtype=np.float32)
            + rng.uniform(-c['code_jitter'], c['code_jitter'], (int(corrupted.sum()), 3)))
    return x, y, kind, corrupted


def horizon_view(x, kind, corrupted, prefix, gap):
    raw = np.concatenate((x[:, :prefix + gap], x[:, -1:]), axis=1)
    hidden_kind = np.concatenate((kind[:, :prefix + gap], kind[:, -1:]), axis=1)
    changed = np.concatenate((corrupted[:, :prefix + gap], corrupted[:, -1:]), axis=1)
    return raw, np.full(len(raw), raw.shape[1], dtype=np.int64), hidden_kind, changed


def data_identity(x, lengths, y):
    return dict(episodes=len(x), actual_events=int(lengths.sum()),
                maximum_length=int(lengths.max()), input_sha256=hashlib.sha256(x.tobytes()).hexdigest(),
                lengths_sha256=hashlib.sha256(lengths.astype('<i8').tobytes()).hexdigest(),
                targets_sha256=hashlib.sha256(y.astype('<f4').tobytes()).hexdigest())
