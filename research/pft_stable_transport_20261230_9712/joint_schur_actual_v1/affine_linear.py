"""One bounded exact Gram elimination; no tolerance-based rank decisions."""
from fractions import Fraction
from affine_contract import need, LiftError

ZERO, ONE = Fraction(0), Fraction(1)


def rational_record(value):
    return {'numerator_hex': format(value.numerator, 'x'),
            'denominator_hex': format(value.denominator, 'x')}


def dot(a, b, work):
    need(len(a) == len(b), 'INTERNAL_DOT_SHAPE')
    total = ZERO
    for x, y in zip(a, b):
        total = work.add(total, work.mul(x, y))
    return total


def gram(K, blocks, work):
    m = len(K[0])
    result = [[ZERO for unused in range(m)] for unused in range(m)]
    for first, end in blocks:
        work.trace['gram_blocks_attempted'] = work.trace.get('gram_blocks_attempted', 0) + 1
        for i in range(m):
            for j in range(i, m):
                local = ZERO
                for a in range(first, end):
                    local = work.add(local, work.mul(K[a][i], K[a][j]))
                result[i][j] = work.add(result[i][j], local)
                result[j][i] = result[i][j]
        work.trace['gram_blocks_completed'] = work.trace.get('gram_blocks_completed', 0) + 1
    return tuple(tuple(row) for row in result)


def response(X, K, work):
    m = len(K[0])
    columns = [tuple(row[j] for row in K) for j in range(m)]
    return tuple(tuple(dot(row, column, work) for column in columns) for row in X)


def lift(coefficients, K, work):
    return tuple(tuple(dot(row, feature, work) for feature in K) for row in coefficients)


def matrix_sub(A, B, work):
    need(len(A) == len(B) and all(len(a) == len(b) for a, b in zip(A, B)),
         'INTERNAL_MATRIX_SHAPE')
    return tuple(tuple(work.sub(a, b) for a, b in zip(arow, brow))
                 for arow, brow in zip(A, B))


def matrix_add(A, B, work):
    need(len(A) == len(B) and all(len(a) == len(b) for a, b in zip(A, B)),
         'INTERNAL_MATRIX_SHAPE')
    return tuple(tuple(work.add(a, b) for a, b in zip(arow, brow))
                 for arow, brow in zip(A, B))


def squared(A, work):
    total = ZERO
    for row in A:
        total = work.add(total, dot(row, row, work))
    return total


def solve_gram(G, rhs_rows, work):
    m, count = len(G), len(rhs_rows)
    need(1 <= m <= 44 and 1 <= count <= 6 and
         all(len(row) == m for row in G) and all(len(row) == m for row in rhs_rows),
         'INTERNAL_GRAM_SOLVE_SHAPE')
    width = 2 * m + count
    aug = [list(G[i]) + [row[i] for row in rhs_rows] +
           [ONE if i == j else ZERO for j in range(m)] for i in range(m)]
    pivots = []
    t = work.trace
    t.update(gram_solve_attempted=1, gram_solve_completed=0,
             combined_rhs_count=count, rank_completed=0, pivot_columns_attempted=0,
             pivots_attempted=0, pivots_completed=0, row_swaps=0,
             elimination_rows_attempted=0, elimination_rows_completed=0)
    for column in range(m):
        t['pivot_columns_attempted'] += 1
        position = len(pivots)
        selected = None
        for candidate in range(position, m):
            if not work.eq(aug[candidate][column], ZERO):
                selected = candidate
                break
        if selected is None:
            continue
        t['pivots_attempted'] += 1
        if selected != position:
            aug[position], aug[selected] = aug[selected], aug[position]
            t['row_swaps'] += 1
        pivot = aug[position][column]
        for j in range(width):
            aug[position][j] = work.div(aug[position][j], pivot)
        for row in range(m):
            if row == position:
                continue
            factor = aug[row][column]
            if work.eq(factor, ZERO):
                continue
            t['elimination_rows_attempted'] += 1
            for j in range(width):
                aug[row][j] = work.sub(aug[row][j], work.mul(factor, aug[position][j]))
            t['elimination_rows_completed'] += 1
        pivots.append(column)
        t['pivots_completed'] += 1
        t['rank_completed'] = len(pivots)
    for row in range(len(pivots), m):
        need(all(work.eq(value, ZERO) for value in aug[row][:m]), 'INTERNAL_RREF_ZERO_ROW')
        for h in range(count):
            if work.eq(aug[row][m + h], ZERO):
                continue
            witness = tuple(aug[row][m + count:])
            t['unreachable_witness_attempted'] = 1
            for column in range(m):
                value = dot(witness, tuple(G[a][column] for a in range(m)), work)
                need(work.eq(value, ZERO), 'INTERNAL_NULL_WITNESS')
            value = dot(witness, rhs_rows[h], work)
            need(not work.eq(value, ZERO), 'INTERNAL_INCONSISTENCY_WITNESS')
            t['unreachable_witness_completed'] = 1
            t['unreachable'] = {'rhs_index': h, 'reduced_row': row,
                                'left_null_vector': [rational_record(x) for x in witness],
                                'nonzero_rhs_pairing': rational_record(value)}
            raise LiftError('UNREACHABLE_EXACT_CONSTRAINTS')
    solutions = []
    for h in range(count):
        solution = [ZERO for unused in range(m)]
        for row, column in enumerate(pivots):
            solution[column] = aug[row][m + h]
        solutions.append(tuple(solution))
    t['gram_rhs_checks_attempted'] = 0
    t['gram_rhs_checks_completed'] = 0
    for solution, rhs in zip(solutions, rhs_rows):
        for row in range(m):
            t['gram_rhs_checks_attempted'] += 1
            need(work.eq(dot(G[row], solution, work), rhs[row]), 'INTERNAL_GRAM_RESIDUAL')
            t['gram_rhs_checks_completed'] += 1
    t['gram_solve_completed'] = 1
    return tuple(solutions), tuple(pivots)
