"""Independent exact boundary review of the proposed PSD construction.

Uses known integer row witnesses for PSD and original quadratic forms for
rejections. No floating eigenvalue threshold participates in any verdict.
"""
import importlib.util
import argparse
import json
import random
import time
from hashlib import sha256
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source', type=Path, required=True)
parser.add_argument('--output-dir', type=Path, required=True)
args = parser.parse_args()
SOURCE = args.source.resolve()
OUTPUT = args.output_dir.resolve()
OUTPUT.mkdir(parents=True, exist_ok=True)
SOURCE_BYTES = SOURCE.read_bytes()
FROZEN = OUTPUT / 'automatic_congruence_reviewed.py'
FROZEN.write_bytes(SOURCE_BYTES)
spec = importlib.util.spec_from_file_location('reviewed_automatic', FROZEN)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def gram(rows):
    return [[sum(row[i] * row[j] for row in rows)
             for j in range(len(rows[0]))] for i in range(len(rows[0]))]


def row_witness_check(rows, result):
    c = result['transform']
    transformed_rows = [[sum(row[k] * c[j][k] for k in range(len(c)))
                         for j in range(len(c))] for row in rows]
    actual = gram(transformed_rows)
    assert all(actual[i][j] == (result['transformed_diagonal'][i] if i == j else 0)
               for i in range(len(c)) for j in range(len(c)))
    return True


def run():
    records = []
    rng = random.Random(20261217)
    for width, count, scale, name in [
        (65, 65, 1 << 31, 'dense_full_width_known_row_gram'),
        (65, 9, 1 << 27, 'singular_full_width_known_row_gram'),
    ]:
        rows = [[rng.randrange(-scale, scale) for _ in range(width)]
                for _ in range(count)]
        if count < width:
            for row in rows:
                row[0] = 0
                row[2] = 2 * row[1]
                row[-1] = 1 << 24
        matrix = gram(rows)
        assert max(abs(x) for row in matrix for x in row) <= 1 << 70
        start = time.perf_counter()
        result = module.construct(matrix)
        seconds = time.perf_counter() - start
        assert result['status'].startswith('psd_'), result
        assert row_witness_check(rows, result)
        assert result['rank'] <= count
        c_bits = max(abs(x).bit_length() for row in result['transform'] for x in row)
        d_bits = max(x.bit_length() for x in result['transformed_diagonal'])
        assert c_bits <= 4673 and d_bits <= 9418
        records.append(dict(case=name, width=width, rows=count, status=result['status'],
                            rank=result['rank'], construction_seconds=seconds,
                            transform_max_bits=c_bits, diagonal_max_bits=d_bits,
                            observed_reduced_bits=result.get('maximum_reduced_word_bits',
                                                            result.get('maximum_observed_bits')),
                            independent_row_witness=True))
        print(json.dumps(records[-1]), flush=True)

    matrix = [[0] * 65 for _ in range(65)]
    matrix[0][0] = 1
    matrix[1][64] = matrix[64][1] = 3
    matrix[64][64] = 7
    result = module.construct(matrix)
    assert result['status'] in ('not_psd', 'indefinite')
    v = result['negative_witness']
    mv = [sum(a * b for a, b in zip(row, v)) for row in matrix]
    exact_negative = sum(a * b for a, b in zip(v, mv))
    assert exact_negative < 0 and exact_negative == result['negative_quadratic']
    records.append(dict(case='zero_pivot_after_positive_with_distant_cross',
                        width=65, quadratic=exact_negative, verdict='not_psd'))

    for value in (1 << 70, -(1 << 70)):
        result = module.construct([[value]])
        expected = 'psd' if value > 0 else 'not_psd'
        assert result['status'].startswith('psd') if value > 0 else result['status'] in ('not_psd', 'indefinite')
        records.append(dict(case='inclusive_entry_boundary', value=value, verdict=expected))
    result = module.construct([[1 << 70]], maximum_bits=32)
    assert result['status'] == 'unresolved_bit_budget'
    records.append(dict(case='small_budget_preserves_unknown', verdict=result['status']))

    invalid = [[], [[0] * 66 for _ in range(66)], [[True]], [[1.0]],
               [[(1 << 70) + 1]], [[1, 0], [1, 1]], [[1, 2]]]
    for matrix in invalid:
        try:
            module.construct(matrix)
        except ValueError:
            pass
        else:
            raise AssertionError('malformed matrix accepted')
    records.append(dict(case='malformed_inputs', rejected=len(invalid)))

    output = dict(schema='hepta.pft.independent-psd-boundary-review.v1',
                  source_sha256=sha256(SOURCE_BYTES).hexdigest(),
                  source=str(SOURCE), frozen_source=str(FROZEN), cases=records, all_checks_passed=True,
                  limits='Synthetic exact arithmetic checks; no native, model quality, or network claim.')
    path = OUTPUT / 'automatic_boundary_review.json'
    path.write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps(dict(result=str(path), all_checks_passed=True)), flush=True)


if __name__ == '__main__':
    run()
