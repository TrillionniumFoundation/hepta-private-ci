"""Finite exact dyadic capacity algebra; no I/O, model imports, or training."""
from fractions import Fraction
import struct

MODULUS = 2147483647
MAX_WORK = 2000000

def need(ok, why):
    if not ok:
        raise ValueError(why)

def step(counters, key, amount=1):
    counters[key] = counters.get(key, 0) + amount
    counters['total_algebra_work'] = counters.get('total_algebra_work', 0) + amount
    need(counters['total_algebra_work'] <= MAX_WORK, 'fixed algebra work cap')

def word_residue(word, counters):
    """IEEE fields -> exact dyadic -> residue, without floating arithmetic."""
    step(counters, 'producer_word_decodes')
    exponent, fraction = (word >> 52) & 2047, word & ((1 << 52) - 1)
    need(exponent != 2047, 'finite binary64 required')
    mantissa = fraction if exponent == 0 else fraction + (1 << 52)
    power = -1074 if exponent == 0 else exponent - 1075
    if word >> 63:
        mantissa = -mantissa
    factor = pow(2, power, MODULUS) if power >= 0 else pow(pow(2, -power, MODULUS), -1, MODULUS)
    return mantissa * factor % MODULUS

def producer_matrix(raw, counters):
    need(type(raw) is bytes and len(raw) == 319 * 48 * 8, 'original H dimensions')
    words = struct.unpack('<' + 'Q' * (319 * 48), raw)
    return [[word_residue(words[i * 48 + j], counters) for j in range(48)] + [1]
            for i in range(319)]

def choose_independent_rows(matrix, counters):
    """Fixed row order and first nonzero pivot; failure is not a real-rank claim."""
    basis, chosen = {}, []
    processed = 0
    for index, source in enumerate(matrix):
        processed += 1
        row = list(source)
        for pivot in sorted(basis):
            factor = row[pivot]
            if factor:
                old = basis[pivot]
                for j in range(pivot, 49):
                    row[j] = (row[j] - factor * old[j]) % MODULUS
                    step(counters, 'rank_row_updates')
        pivot = next((j for j, v in enumerate(row) if v), None)
        if pivot is None:
            continue
        inverse = pow(row[pivot], -1, MODULUS)
        for j in range(pivot, 49):
            row[j] = row[j] * inverse % MODULUS
            step(counters, 'rank_row_normalizations')
        basis[pivot] = row
        chosen.append(index)
        if len(chosen) == 49:
            break
    return chosen, processed, sorted(basis)

def inverse_minor(matrix, chosen, counters):
    need(len(chosen) == 49 and len(set(chosen)) == 49, 'one square minor')
    rows = [list(matrix[i]) + [int(j == k) for j in range(49)]
            for k, i in enumerate(chosen)]
    for col in range(49):
        pivot = next((r for r in range(col, 49) if rows[r][col]), None)
        need(pivot is not None, 'selected modular minor invertible')
        rows[col], rows[pivot] = rows[pivot], rows[col]
        scale = pow(rows[col][col], -1, MODULUS)
        for j in range(98):
            rows[col][j] = rows[col][j] * scale % MODULUS
            step(counters, 'inverse_normalizations')
        for r in range(49):
            if r == col or rows[r][col] == 0:
                continue
            scale = rows[r][col]
            for j in range(98):
                rows[r][j] = (rows[r][j] - scale * rows[col][j]) % MODULUS
                step(counters, 'inverse_row_updates')
    need(all(rows[i][:49] == [int(i == j) for j in range(49)] for i in range(49)),
         'inverse producer full left identity')
    return [row[49:] for row in rows]

def verify_original_minor(raw, chosen, inverse, counters):
    """Independent float.as_integer_ratio decoder plus matrix multiplication.

    Does not use producer_matrix, word_residue, elimination, or recompute rank.
    The exact IEEE value is recovered by as_integer_ratio, not a numerical fit.
    """
    need(len(raw) == 319 * 48 * 8 and len(chosen) == 49 and len(set(chosen)) == 49,
         'checker complete original H/minor')
    need(all(type(i) is int and 0 <= i < 319 for i in chosen), 'checker row identities')
    need(len(inverse) == 49 and all(len(row) == 49 for row in inverse), 'inverse shape')
    need(all(type(x) is int and 0 <= x < MODULUS for row in inverse for x in row),
         'canonical inverse residues')
    matrix = []
    for i in chosen:
        row = []
        for j in range(48):
            value, = struct.unpack_from('<d', raw, 8 * (48 * i + j))
            numerator, denominator = value.as_integer_ratio()
            row.append(numerator % MODULUS * pow(denominator, -1, MODULUS) % MODULUS)
            step(counters, 'checker_ratio_decodes')
        matrix.append(row + [1])
    for i in range(49):
        for j in range(49):
            total = 0
            for k in range(49):
                total += matrix[i][k] * inverse[k][j]
                step(counters, 'checker_product_terms')
            need(total % MODULUS == int(i == j), 'original minor times saved inverse')
    return {'all_2401_entries_equal_identity':True, 'real_column_rank':49,
            'proof':'dyadic reduction preserves products; AB=I mod odd m implies det(A) nonzero over Q',
            'prime_assumption_needed':False, 'new_elimination_in_checker':0}

def transpose(a):
    return [list(x) for x in zip(*a)]

def multiply(a, b, counters):
    need(a and b and len(a[0]) == len(b), 'small matrix dimensions')
    out = []
    for row in a:
        dest = []
        for col in transpose(b):
            value = Fraction(0)
            for x, y in zip(row, col):
                value += x * y
                step(counters, 'small_exact_product_terms')
            need(max(value.numerator.bit_length(), value.denominator.bit_length()) <= 256,
                 'small exact case bit cap')
            dest.append(value)
        out.append(dest)
    return out

def invert_small(a, counters):
    n = len(a)
    need(1 <= n <= 2 and all(len(row) == n for row in a), 'fixed one/two-column cases')
    rows = [[Fraction(x) for x in row] + [Fraction(i == j) for j in range(n)]
            for i, row in enumerate(a)]
    for col in range(n):
        pivot = next((i for i in range(col, n) if rows[i][col]), None)
        need(pivot is not None, 'fixed retained Gram invertible')
        rows[col], rows[pivot] = rows[pivot], rows[col]
        scale = rows[col][col]
        rows[col] = [v / scale for v in rows[col]]
        step(counters, 'small_exact_row_terms', 2*n)
        for i in range(n):
            if i == col:
                continue
            scale = rows[i][col]
            rows[i] = [v - scale * w for v, w in zip(rows[i], rows[col])]
            step(counters, 'small_exact_row_terms', 2*n)
    return [row[n:] for row in rows]

def encode_fraction(v):
    v = Fraction(v)
    return [str(v.numerator), str(v.denominator)]

def absorption_case(s, r, w, metric, expected_u, expected_cost, counters):
    """Unnormalized weighted sum-of-squares, not a claimed benchmark mean."""
    s, r, w = ([[Fraction(x) for x in row] for row in a] for a in (s, r, w))
    ss = multiply(transpose(s), s, counters)
    sr = multiply(transpose(s), r, counters)
    rr = multiply(transpose(r), r, counters)
    inverse = invert_small(ss, counters)
    mapping = multiply(inverse, sr, counters)
    u = multiply(mapping, w, counters)
    compensated, removed = multiply(s, u, counters), multiply(r, w, counters)
    residual = [[a-b for a,b in zip(x,y)] for x,y in zip(compensated, removed)]
    normal = multiply(transpose(s), residual, counters)
    direct = sum(Fraction(metric[j])*v*v for row in residual for j,v in enumerate(row))
    reduction = multiply(transpose(sr), mapping, counters)
    schur = [[a-b for a,b in zip(x,y)] for x,y in zip(rr,reduction)]
    projected = multiply(transpose(w), multiply(schur,w,counters), counters)
    via_schur = sum(Fraction(metric[j])*projected[j][j] for j in range(len(metric)))
    need(u == [[Fraction(x) for x in row] for row in expected_u], 'frozen compensation literal')
    need(direct == via_schur == Fraction(expected_cost), 'direct and Schur costs equal literal')
    need(all(v == 0 for row in normal for v in row), 'all exact normal equations')
    return {'compensation':[[encode_fraction(v) for v in row] for row in u],
            'residual':[[encode_fraction(v) for v in row] for row in residual],
            'direct_cost':encode_fraction(direct), 'schur_cost':encode_fraction(via_schur),
            'normal_equations_all_zero':True}

def fixed_four_cases(counters):
    cases = [
        ('one_redundant_channel', [[1,0],[0,1],[1,1]], [[2],[3],[5]], [[4,-2]],
         [1,1], [[8,-4],[12,-6]], 0),
        ('independent_channel_weighted_cost', [[1],[1]], [[1],[-1]], [[2,-1]],
         [2,3], [[0,0]], 22),
        ('two_joint_redundant_channels', [[1,0],[0,1],[1,1]], [[2,1],[3,-1],[5,0]],
         [[1,2],[-2,3]], [1,1], [[0,7],[5,3]], 0),
        ('zero_outgoing_independent_channel', [[1],[1]], [[1],[-1]], [[0,0]],
         [2,3], [[0,0]], 0),
    ]
    result = []
    for name, *args in cases:
        result.append(dict(name=name, result=absorption_case(*args, counters)))
    return result
