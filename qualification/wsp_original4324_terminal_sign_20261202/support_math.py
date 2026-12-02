"""Deterministic exact support refinement; no optimizer or model evaluator."""
from fractions import Fraction as F
from math import lcm


def normalized_kernel(rows, seed, check=lambda: None):
    """Solve rows.T * lambda = 0, sum(lambda) = 1 by exact Bareiss elimination.

    First nonzero row pivots and the input column order are fixed. In a
    rank-deficient system, free coordinates retain normalized input weights.
    Negative reconstructed coordinates are reported, never projected away.
    """
    count = len(rows)
    if not count:
        return {"status": "EMPTY_SUPPORT", "rank": 0, "variables": 0}, None
    width = len(rows[0])
    assert all(len(row) == width for row in rows) and len(seed) == count
    seed = [F(value) for value in seed]
    assert all(value > 0 for value in seed)
    seed_sum = sum(seed, F(0))
    seed = [value / seed_sum for value in seed]
    exact = [[F(rows[j][i]) for j in range(count)] + [F(0)]
             for i in range(width)]
    exact.append([F(1)] * count + [F(1)])
    matrix = []
    for row in exact:
        scale = lcm(*(value.denominator for value in row))
        matrix.append([value.numerator * (scale // value.denominator) for value in row])
    pivot_columns = []
    active = 0
    previous = 1
    for column in range(count):
        check()
        pivot_row = next((i for i in range(active, len(matrix)) if matrix[i][column]), None)
        if pivot_row is None:
            continue
        matrix[active], matrix[pivot_row] = matrix[pivot_row], matrix[active]
        pivot = matrix[active][column]
        for i in range(active + 1, len(matrix)):
            factor = matrix[i][column]
            for j in range(column + 1, count + 1):
                numerator = pivot * matrix[i][j] - factor * matrix[active][j]
                assert numerator % previous == 0
                matrix[i][j] = numerator // previous
            matrix[i][column] = 0
        previous = pivot
        pivot_columns.append(column)
        active += 1
        if active == len(matrix):
            break
    report = {"rank": active, "variables": count, "equations": width + 1,
              "free_variables": count - active, "pivot_columns": pivot_columns}
    if any(not any(row[:count]) and row[count] for row in matrix):
        report["status"] = "NO_NORMALIZED_KERNEL_ON_THIS_SUPPORT"
        return report, None
    answer = list(seed)
    for i in range(active - 1, -1, -1):
        column = pivot_columns[i]
        remainder = sum((F(matrix[i][j]) * answer[j]
                         for j in range(column + 1, count)), F(0))
        answer[column] = (F(matrix[i][count]) - remainder) / matrix[i][column]
    # Independent dense rational reconstruction, without the elimination state.
    residual = [sum((answer[j] * F(rows[j][i]) for j in range(count)), F(0))
                for i in range(width)]
    assert residual == [F(0)] * width and sum(answer, F(0)) == 1
    report.update({"exact_zero_stationarity_columns": width,
                   "normalized_sum_exact": "1",
                   "negative_coordinates": sum(value < 0 for value in answer),
                   "positive_coordinates": sum(value > 0 for value in answer),
                   "zero_coordinates": sum(value == 0 for value in answer)})
    report["status"] = ("EXACT_NONNEGATIVE_NORMALIZED_KERNEL" if all(value >= 0 for value in answer)
                        else "DETERMINISTIC_RECONSTRUCTION_HAS_NEGATIVE_COORDINATES")
    return report, answer


def weighted_sum(weights, values):
    assert len(weights) == len(values)
    return sum((F(a) * F(b) for a, b in zip(weights, values)), F(0))


def strict_terminal_witness(rows, weights):
    """Nonzero nonnegative multipliers of strict negative rows imply 0 < 0."""
    if weights is None or not weights or any(value < 0 for value in weights):
        return False
    assert len(rows) == len(weights)
    return (sum(weights, F(0)) > 0 and
            all(sum((F(row[j]) * value for row, value in zip(rows, weights)), F(0)) == 0
                for j in range(len(rows[0]))))
