"""Independent readback of frozen real-activation PSD diagnostics.

Quantization uses exact Fraction rounding. Integer moments are reconstructed
from original rows, and the PSD identity is checked in row space (X C^T)^T(X C^T).
No new model forward or statistical replication is performed.
"""
import argparse
from fractions import Fraction
from hashlib import sha1, sha256
import json
from pathlib import Path
import time
import numpy as np

WIDTHS = (1, 4, 16, 32, 64)
EXPECTED_INPUT = '7d4ea6b231b9a4e231609d6de5c98d31232913ea186f2c5d6d2860f729968b82'
EXPECTED_BLOB = '6cf07a862f17d63f13399cd70a1c932f39ca7cb5'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def quantize(value, exponent):
    return round(Fraction.from_float(float(value)) * (1 << exponent))


def moments(rows, targets):
    size = len(rows[0])
    columns = list(zip(*rows))
    matrix = [[sum(a * b for a, b in zip(columns[i], columns[j]))
               for j in range(size)] for i in range(size)]
    rhs = [sum(a * b for a, b in zip(column, targets)) for column in columns]
    return matrix, rhs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--diagnostic', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    content = args.input.read_bytes()
    assert sha256(content).hexdigest() == EXPECTED_INPUT
    assert sha1(b'blob ' + str(len(content)).encode() + b'\0' + content).hexdigest() == EXPECTED_BLOB
    data = np.load(args.input, allow_pickle=False)
    hidden, gaps = data['hidden'], data['gaps']
    assert hidden.shape == (244, 512) and hidden.dtype == np.float32
    assert gaps.shape == (244,) and gaps.dtype == np.float64
    assert np.isfinite(hidden).all() and np.isfinite(gaps).all()
    targets = [quantize(value, 19) for value in gaps]
    assert max(map(abs, targets)) <= 8 * (1 << 24)
    completed = args.diagnostic / 'completed_run'
    first = args.diagnostic / 'first_run'
    summary = json.loads((completed / 'results.json').read_text())
    assert summary['input_sha256'] == EXPECTED_INPUT
    for name, field in [('PROTOCOL.md', 'protocol_sha256'), ('diagnose.py', 'runner_sha256'),
                        ('producer_first_run.py', 'producer_sha256')]:
        assert digest(args.diagnostic / name) == summary[field]
    records = []
    for width, case in zip(WIDTHS, summary['cases'], strict=True):
        start = time.perf_counter()
        assert case['feature_width'] == width
        path = completed / f'width_{width}.json'
        assert path.name == case['fixture_file'] and digest(path) == case['fixture_sha256']
        fixture = json.loads(path.read_text())
        rows = [[quantize(value, 17) for value in row[:width]] + [1 << 24]
                for row in hidden]
        assert max(abs(value) for row in rows for value in row) <= 8 * (1 << 24)
        matrix, rhs = moments(rows, targets)
        assert matrix == fixture['gram_q48'] and rhs == fixture['rhs_q48']
        a, b = moments(rows[:122], targets[:122]), moments(rows[122:], targets[122:])
        assert [[x + y for x, y in zip(ra, rb)] for ra, rb in zip(a[0], b[0])] == matrix
        assert [x + y for x, y in zip(a[1], b[1])] == rhs
        witness = fixture['witness']
        c, diagonal = witness['transform'], witness['transformed_diagonal']
        size = width + 1
        assert len(c) == size and all(len(row) == size for row in c)
        assert all(c[i][i] > 0 for i in range(size))
        assert all(c[i][j] == 0 for i in range(size) for j in range(i + 1, size))
        transformed = [[sum(value * weight for value, weight in zip(row, crow))
                        for crow in c] for row in rows]
        columns = list(zip(*transformed))
        for i in range(size):
            for j in range(i + 1):
                value = sum(a * b for a, b in zip(columns[i], columns[j]))
                assert value == (diagonal[i] if i == j else 0)
        assert all(value >= 0 for value in diagonal)
        rank = sum(value > 0 for value in diagonal)
        c_bits = max(abs(value).bit_length() for row in c for value in row)
        d_bits = max(value.bit_length() for value in diagonal)
        margins = [row[i] - sum(abs(x) for j, x in enumerate(row) if i != j)
                   for i, row in enumerate(matrix)]
        assert rank == case['rank'] == witness['rank']
        assert c_bits == case['maximum_transform_bits'] and d_bits == case['maximum_diagonal_bits']
        assert min(margins) == case['minimum_original_sdd_margin']
        assert case['original_sdd'] == (min(margins) >= 0)
        assert witness['status'] == case['producer_status'] == 'psd_transform_outside_native_word_bound'
        assert c_bits <= 5120 and d_bits <= 10240
        if width < 64:
            assert path.read_bytes() == (first / path.name).read_bytes()
        record = dict(feature_width=width, exact_source_quantization=True,
                      gram_rhs_equal=True, split_sum_equal=True,
                      original_row_congruence_identity=True, rank=rank,
                      transform_bits=c_bits, diagonal_bits=d_bits,
                      original_sdd=False, within_new_witness_word_limits=True,
                      readback_seconds=time.perf_counter() - start)
        records.append(record)
        print(json.dumps(record), flush=True)

    failure = json.loads((first / 'FAILURE.json').read_text())
    for item in failure['files']:
        path = first / item['name']
        assert path.stat().st_size == item['bytes'] and digest(path) == item['sha256']
        try:
            json.loads(path.read_text())
            valid = True
        except json.JSONDecodeError:
            valid = False
        assert valid == item['complete_json']
    partial = (first / 'width_64.json').read_bytes()
    assert (completed / 'width_64.json').read_bytes().startswith(partial)
    output = dict(schema='hepta.pft.independent-real-activation-readback.v1',
                  input_sha256=EXPECTED_INPUT, git_blob_sha1=EXPECTED_BLOB,
                  cases=records, first_four_repeat_bytes_identical=True,
                  failed_width64_is_exact_prefix=True,
                  source_identities_match=True, all_checks_passed=True,
                  notes=['maximum_observed_exact_bits is reduced-word telemetry, not every temporary product',
                         'large producer transforms do not prove absence of other old-profile transforms',
                         'deterministic repeat after output ENOSPC is not an independent model sample',
                         'this readback performs no model forward, native execution, or physical peer exchange'])
    args.output.write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps(dict(output=str(args.output), all_checks_passed=True)), flush=True)


if __name__ == '__main__':
    main()
