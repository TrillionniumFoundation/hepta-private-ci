#!/usr/bin/env python3
"""Independent integer reference and deterministic CellHead ABI corpus.

This authoring tool never loads a native implementation. Native qualification
must consume the frozen byte corpus, not regenerate different cases.
"""
from __future__ import annotations

import argparse
import base64
from collections import Counter
from dataclasses import dataclass
import gzip
import hashlib
from itertools import chain
import json
from pathlib import Path
import random
import struct
from typing import Iterator

Q = 1 << 24
MAX = 8 * Q
MASK = (1 << 64) - 1
WIDTHS = (1, 2, 3, 7, 64, 511, 512, 513, 1023, 1024, 2048, 4096)
ACTIONS = (1, 2, 7, 16)
RANDOM_SEEDS = (20261213, 20261214, 1729, 0x5EED)


@dataclass(frozen=True)
class Case:
    name: str
    family: str
    frame: bytes
    provenance: dict | None = None


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def word(value: int) -> bytes:
    return struct.pack('<Q', value & MASK)


def patch(frame: bytes, offset: int, value: int) -> bytes:
    assert 0 <= offset <= len(frame) - 8
    return frame[:offset] + word(value) + frame[offset + 8:]


def make_frame(features: list[int], rows: list[list[int]], biases: list[int],
               threshold: int = 0) -> bytes:
    d, r = len(features), len(rows)
    assert d > 0 and 3 <= r <= 18 and len(biases) == r
    assert all(len(row) == d for row in rows)
    header = [1, d, r - 2, threshold, 0, 0, 0xFEDCBA9876543210, 0]
    values = header + features + [v for row in rows for v in row] + biases
    values += [0x6123456789ABCDE0 + j for j in range(r)]
    return b''.join(word(v) for v in values)


def trunc_div(numerator: int, denominator: int) -> int:
    magnitude = abs(numerator) // denominator
    return -magnitude if numerator < 0 else magnitude


def oracle(frame: bytes) -> tuple[int, bytes]:
    """Return status and entire expected frame, using arbitrary integers.

    The complete dot numerator is computed before one signed truncation.
    No HIA quotient/remainder decomposition is used. Input validation precedes
    all row computation, so malformed parameters take status-1 precedence.
    """
    if len(frame) < 64:
        return 1, frame
    version, d, k, threshold, r0, r1, _, r2 = struct.unpack_from('<8Q', frame)
    if version != 1 or not 1 <= d <= 4096 or not 1 <= k <= 16:
        return 1, frame
    if threshold > MAX or r0 or r1 or r2:
        return 1, frame
    rows = k + 2
    size = 64 + 8 * (d + rows * d + 2 * rows)
    if len(frame) != size:
        return 1, frame
    input_words = d + rows * d + rows
    params = struct.unpack_from(f'<{input_words}q', frame, 64)
    if any(v < -MAX or v > MAX for v in params):
        return 1, frame
    features = params[:d]
    weights = params[d:d + rows * d]
    biases = params[d + rows * d:]
    scores = []
    for row in range(rows):
        total = biases[row] * Q
        total += sum(x * w for x, w in zip(features, weights[row*d:(row+1)*d]))
        score = trunc_div(total, Q)
        if score < -MAX or score > MAX:
            return 2, frame
        scores.append(score)
    if scores[-1] < 0:
        return 2, frame
    result = bytearray(frame)
    struct.pack_into('<Q', result, 48, int(scores[-1] > threshold))
    output_offset = 64 + 8 * input_words
    struct.pack_into(f'<{rows}q', result, output_offset, *scores)
    return 0, bytes(result)


def output_summary(status: int, frame: bytes) -> dict:
    if status:
        return {'status': status, 'frame_sha256': sha(frame)}
    _, d, k = struct.unpack_from('<3Q', frame)
    rows = k + 2
    off = 64 + 8 * (d + rows * d + rows)
    return {'status': 0, 'frame_sha256': sha(frame),
            'scores': list(struct.unpack_from(f'<{rows}q', frame, off)),
            'abstain': struct.unpack_from('<Q', frame, 48)[0]}


def iter_cases() -> Iterator[Case]:
    # All width/action pairs have both zero and dense accepted controls.
    for d in WIDTHS:
        for k in ACTIONS:
            r = k + 2
            bias = [(-1 if j & 1 else 1) * (j + 1) for j in range(r)]
            bias[-2], bias[-1] = -Q, Q
            yield Case(f'zero-d{d}-k{k}', 'shape_zero',
                       make_frame([0]*d, [[0]*d for _ in range(r)], bias, Q))
            x = [((i * 31337 + 17) % (2*Q + 1)) - Q for i in range(d)]
            w = [[((i*17 + j*13) % 63)-31 for i in range(d)] for j in range(r)]
            yield Case(f'dense-d{d}-k{k}', 'shape_dense_fractional',
                       make_frame(x, w, bias, Q))

    # Positive AND negative prefixes, including sums beyond signed i64.
    for d in (128, 512, 2048, 4096):
        for k in (1, 16):
            for sign in (-1, 1):
                one = [sign*MAX]*(d//2) + [-sign*MAX]*(d//2)
                bias = [0]*(k+2)
                bias[-2], bias[-1] = -MAX, MAX
                yield Case(f'prefix-cancel-d{d}-k{k}-s{sign}', 'large_prefix_cancellation',
                           make_frame([MAX]*d, [one[:] for _ in bias], bias, MAX))

    residues = (-Q-1, -Q, -Q+1, -1, 0, 1, Q-1, Q, Q+1)
    for sign in (-1, 1):
        for residue in residues:
            d, k = 4096, 16
            one = [sign*MAX]*2047 + [-sign*MAX]*2047 + [residue, 0]
            x = [MAX]*4094 + [1, 1]
            rows = [one[:] for _ in range(k+1)] + [[0]*d]
            yield Case(f'wide-residual-s{sign}-n{residue}', 'wide_final_residue',
                       make_frame(x, rows, [0]*(k+2), 0))

    for b in (-1, 0, 1):
        for residue in residues:
            yield Case(f'signed-final-b{b}-n{residue}', 'signed_final_truncation',
                       make_frame([1], [[residue], [-residue], [0]], [b, -b, 0]))
    for sign in (-1, 1):
        yield Case(f'per-product-truncation-s{sign}', 'aggregate_fractional_carry',
                   make_frame([1, 1], [[sign*(Q-1)]*2, [0, 0], [0, 0]], [0, 0, 0]))
        yield Case(f'nearest-vs-truncation-s{sign}', 'nearest_is_not_truncation',
                   make_frame([1], [[sign*(Q//2+1)], [0], [0]], [0, 0, 0]))
    for sign in (-1, 1):
        for residue in residues:
            yield Case(f'output-boundary-s{sign}-n{residue}', 'output_check_after_truncation',
                       make_frame([1], [[residue], [0], [0]], [sign*MAX, 0, 0]))
    for row in (0, 8, 15, 16, 17):
        for sign in (-1, 1):
            weights, biases = [[0]*3 for _ in range(18)], [0]*18
            weights[row][0], biases[row] = sign*Q, sign*MAX
            yield Case(f'range-fail-row{row}-s{sign}', 'late_output_rejection',
                       make_frame([1, 0, 0], weights, biases))
    for threshold in (0, 1, MAX):
        for residue in residues:
            yield Case(f'uncertainty-t{threshold}-n{residue}', 'uncertainty_after_truncation',
                       make_frame([1], [[0], [0], [residue]], [0, 0, 0], threshold))
    for threshold in (0, Q, MAX):
        for delta in (-1, 0, 1):
            target = threshold + delta
            b = min(MAX, max(-MAX, target))
            residue = (target - b) * Q
            yield Case(f'threshold-t{threshold}-delta{delta}', 'strict_threshold',
                       make_frame([1], [[0], [0], [residue]], [0, 0, b], threshold))
    for sign in (-1, 1):
        yield Case(f'maximum-same-sign-{sign}', 'maximum_semantic_rejection',
                   make_frame([MAX]*4096, [[sign*MAX]*4096 for _ in range(18)], [0]*18))

    base = make_frame([1, 2, 3], [[0, 0, 0] for _ in range(4)], [0, 0, 0, 0])
    for length in (0, 1, 7, 8, 15, 16, 23, 24, 31, 32, 47, 48, 55, 56, 63,
                   64, 65, 87, len(base)-8, len(base)-1):
        yield Case(f'length-short-{length}', 'malformed_length', base[:length])
    for length in (1, 8):
        yield Case(f'length-extra-{length}', 'malformed_length', base + b'\xA5'*length)
    controls = [(0, v) for v in (0, 2, MASK)]
    controls += [(offset, v) for offset in (32, 40, 56) for v in (1, MASK)]
    controls += [(8, v) for v in (0, 4097, 1<<63, MASK)]
    controls += [(16, v) for v in (0, 17, 1<<63, MASK)]
    controls += [(24, v) for v in (-1, MAX+1, 1<<63)]
    for offset, value in controls:
        yield Case(f'header-o{offset}-v{value}', 'malformed_header', patch(base, offset, value))
    for value in (0, 1, MASK):
        yield Case(f'initial-abstain-{value}', 'ignored_initial_outputs', patch(base, 48, value))
    groups = {'feature': (64, 3), 'weight': (64+8*3, 12), 'bias': (64+8*15, 4)}
    for kind, (offset, size) in groups.items():
        for index in (0, size//2, size-1):
            for value in (-MAX-1, MAX+1, -(1<<63), (1<<63)-1):
                yield Case(f'domain-{kind}-i{index}-v{value}', 'parameter_domain',
                           patch(base, offset+8*index, value))
    fail = make_frame([MAX]*4096, [[MAX]*4096 for _ in range(18)], [0]*18)
    last_weight = 64 + 8*(4096 + 18*4096 - 1)
    yield Case('invalid-last-weight-before-semantic-error', 'validation_precedes_arithmetic',
               patch(fail, last_weight, MAX+1))
    last_bias = 64 + 8*(4096 + 18*4096 + 17)
    yield Case('invalid-last-bias-before-semantic-error', 'validation_precedes_arithmetic',
               patch(fail, last_bias, -MAX-1))

    # No rejection/re-drawing of random samples. The dense dot bound is Q;
    # uncertainty bias 2Q remains positive even at the pessimistic bound.
    for seed in RANDOM_SEEDS:
        rng = random.Random(seed)
        for index in range(24):
            d, k = WIDTHS[index % len(WIDTHS)], ACTIONS[(index // 3) % len(ACTIONS)]
            x = [rng.randint(-MAX, MAX) for _ in range(d)]
            rows = [[rng.randint(-512, 512) for _ in range(d)] for _ in range(k+2)]
            biases = [rng.randint(-Q, Q) for _ in range(k+1)] + [2*Q]
            yield Case(f'random-dense-s{seed}-i{index}', 'seeded_dense_bounded',
                       make_frame(x, rows, biases, rng.randint(0, MAX)))
        for index, d in enumerate((2, 4, 8, 64, 512, 4096)):
            k = ACTIONS[index % len(ACTIONS)]
            half = [rng.randint(-MAX, MAX) for _ in range(d//2)]
            rows = []
            for _ in range(k+2):
                weights = [rng.randint(-MAX, MAX) for _ in half]
                rows.append(weights + [-v for v in weights])
            biases = [rng.randint(-MAX, MAX) for _ in range(k+1)] + [rng.randint(0, MAX)]
            yield Case(f'random-cancel-s{seed}-i{index}', 'seeded_exact_cancellation',
                       make_frame(half+half, rows, biases, rng.randint(0, MAX)))


def extra_cases(path: Path | None) -> Iterator[Case]:
    if path is None:
        return
    with path.open() as stream:
        for line in stream:
            row = json.loads(line)
            provenance = {k: v for k, v in row.items() if k not in ('name', 'family', 'frame_base64')}
            yield Case(row['name'], row['family'], base64.b64decode(row['frame_base64'], validate=True), provenance)


def freeze(output: Path, extra: Path | None = None) -> dict:
    output.mkdir(parents=True, exist_ok=False)
    raw_hash = hashlib.sha256()
    names, records, counts, statuses = set(), [], Counter(), Counter()
    packed_path = output / 'CASES.jsonl.gz'
    with packed_path.open('wb') as raw, gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0) as gz:
        for case in chain(iter_cases(), extra_cases(extra)):
            if case.name in names:
                raise ValueError('duplicate case name: ' + case.name)
            names.add(case.name)
            status, result = oracle(case.frame)
            counts[case.family] += 1
            statuses[str(status)] += 1
            row = {'name': case.name, 'family': case.family,
                   'frame_base64': base64.b64encode(case.frame).decode(),
                   'input_sha256': sha(case.frame), 'bytes': len(case.frame),
                   'expected': output_summary(status, result)}
            if case.provenance is not None:
                row['provenance'] = case.provenance
            line = (json.dumps(row, sort_keys=True, separators=(',', ':')) + '\n').encode()
            raw_hash.update(line)
            gz.write(line)
            records.append({'name': case.name, 'family': case.family, 'bytes': len(case.frame),
                            'input_sha256': row['input_sha256'], 'expected': row['expected']})
    packed = packed_path.read_bytes()
    parts = []
    for number, offset in enumerate(range(0, len(packed), 490000)):
        part = packed[offset:offset+490000]
        name = f'CASES.jsonl.gz.part{number:02d}'
        (output/name).write_bytes(part)
        parts.append({'path': name, 'bytes': len(part), 'sha256': sha(part)})
    packed_path.unlink()
    manifest = {'schema': 'hepta.cell-head.numeric-corpus.v1',
                'generator_sha256': sha(Path(__file__).read_bytes()),
                'oracle': 'Python arbitrary integers; original complete dot numerator, one signed truncation',
                'random_seeds': list(RANDOM_SEEDS),
                'case_count': len(records), 'families': dict(counts),
                'expected_status_counts': dict(statuses),
                'compressed_bytes': len(packed), 'compressed_sha256': sha(packed),
                'uncompressed_sha256': raw_hash.hexdigest(), 'parts': parts,
                'extra_source_jsonl_sha256': sha(extra.read_bytes()) if extra else None,
                'native_candidate_executed': False, 'counts_are_not_independent_scientific_samples': True}
    (output/'MANIFEST.json').write_text(json.dumps(manifest, indent=2, sort_keys=True)+'\n')
    index = json.dumps(records, indent=2, sort_keys=True).encode()+b'\n'
    if len(index) <= 490000:
        (output/'INDEX.json').write_bytes(index)
    else:
        for number, start in enumerate(range(0, len(records), 300)):
            (output/f'INDEX.part{number:02d}.json').write_text(
                json.dumps(records[start:start+300], indent=2, sort_keys=True)+'\n')
    return manifest


def load_frozen_cases(directory: Path) -> Iterator[dict]:
    manifest = json.loads((directory/'MANIFEST.json').read_text())
    chunks = []
    for entry in manifest['parts']:
        data = (directory/entry['path']).read_bytes()
        assert len(data) == entry['bytes'] and sha(data) == entry['sha256']
        chunks.append(data)
    packed = b''.join(chunks)
    assert sha(packed) == manifest['compressed_sha256']
    raw = gzip.decompress(packed)
    assert sha(raw) == manifest['uncompressed_sha256']
    lines = raw.splitlines()
    assert len(lines) == manifest['case_count']
    for line in lines:
        row = json.loads(line)
        frame = base64.b64decode(row.pop('frame_base64'), validate=True)
        assert len(frame) == row['bytes'] and sha(frame) == row['input_sha256']
        row['frame'] = frame
        yield row


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--extra-jsonl', type=Path)
    args = parser.parse_args()
    print(json.dumps(freeze(args.output, args.extra_jsonl), indent=2, sort_keys=True))
