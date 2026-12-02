"""Independent modular minor verifier; no neural execution or data selection."""
import json
from pathlib import Path
import struct


def ratio_mod(word, prime):
    """Alternative to the producer's manual exponent/mantissa conversion."""
    value = struct.unpack('<d', struct.pack('<Q', word))[0]
    numerator, denominator = value.as_integer_ratio()
    assert denominator > 0 and denominator & (denominator - 1) == 0
    return (numerator % prime) * pow(denominator % prime, -1, prime) % prime


def determinant_by_lower_elimination(matrix, prime, guard, work):
    """Unnormalized lower elimination, separate from producer Gauss-Jordan."""
    a = [list(row) for row in matrix]
    n = len(a)
    determinant = 1
    for column in range(n):
        guard()
        pivot_row = next((j for j in range(column, n) if a[j][column]), None)
        assert pivot_row is not None
        if pivot_row != column:
            a[column], a[pivot_row] = a[pivot_row], a[column]
            determinant = -determinant % prime
        pivot = a[column][column]
        determinant = determinant * pivot % prime
        inverse_pivot = pow(pivot, -1, prime)
        for row in range(column + 1, n):
            factor = a[row][column] * inverse_pivot % prime
            if factor:
                for k in range(column + 1, n):
                    a[row][k] = (a[row][k] - factor * a[column][k]) % prime
                work['independent_determinant_multiply_subtracts'] += n-column-1
            a[row][column] = 0
    return determinant


def verify_certificate(path, expected_rows, expected_prime, guard, work):
    cert = json.loads(Path(path).read_text())
    prime = cert['prime']
    assert prime == expected_prime == 2147483647
    assert cert['columns_in_full_augmented_H'] == 49
    rows = cert['selected_rows']
    columns = cert['minor_columns']
    rank = cert['minor_order']
    assert rank == len(rows) == len(columns)
    assert columns == sorted(set(columns))
    assert all(type(j) is int and 0 <= j < 49 for j in columns)
    assert len({(r['world'], r['row_index']) for r in rows}) == rank
    assert [r['global_index'] for r in rows] == sorted(r['global_index'] for r in rows)
    matrix = []
    for row in rows:
        guard()
        words = [int(x, 16) for x in row['original_f64_words_hex']]
        assert len(words) == 49 and all(0 <= x < 2**64 for x in words)
        raw = struct.pack('<49Q', *words)
        assert raw == expected_rows[(row['world'], row['row_index'])]
        converted = [ratio_mod(word, prime) for word in words]
        work['independent_ratio_conversions'] += 49
        matrix.append([converted[j] for j in columns])
    assert matrix == cert['minor_mod_p']
    inverse = cert['inverse_mod_p']
    assert len(inverse) == rank and all(len(row) == rank for row in inverse)
    assert all(type(x) is int and 0 <= x < prime for row in inverse for x in row)
    # Verify both products directly; neither uses either elimination routine.
    for left, right in [(matrix, inverse), (inverse, matrix)]:
        for i in range(rank):
            guard()
            for j in range(rank):
                value = sum(left[i][k] * right[k][j] for k in range(rank)) % prime
                assert value == int(i == j)
                work['independent_identity_entries'] += 1
                work['independent_identity_multiplications'] += rank
    determinant = determinant_by_lower_elimination(matrix, prime, guard, work)
    assert determinant == cert['determinant_mod_p'] and determinant != 0
    return {
        'minor_order': rank,
        'all_selected_raw_rows_match_original_H': True,
        'alternative_exact_ratio_conversion_matches': True,
        'both_matrix_inverse_products_equal_identity': True,
        'determinant_matches_separate_lower_elimination': True,
        'determinant_mod_p': determinant,
        'scope': 'Checks serialized minor and inverse against original row bytes; no neural, RN or value-DP work.'
    }
