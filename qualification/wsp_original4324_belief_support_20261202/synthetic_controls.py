"""Exact support-algebra controls, using no model data or numerical optimizer."""
from fractions import Fraction as F
import json
import random
from support_math import normalized_kernel, strict_terminal_witness


def main():
    cases = []
    report, weights = normalized_kernel([[1], [-1]], [F(3, 5), F(2, 5)])
    assert weights == [F(1, 2), F(1, 2)] and report["rank"] == 2
    assert strict_terminal_witness([[1], [-1]], weights)
    cases.append("opposite_strict_rows_exact_positive_kernel")
    report, weights = normalized_kernel([[1], [2]], [F(1), F(1)])
    assert weights == [F(2), F(-1)] and not strict_terminal_witness([[1], [2]], weights)
    cases.append("negative_reconstruction_not_projected_or_certified")
    report, weights = normalized_kernel([[1, 0], [0, 1]], [F(1), F(1)])
    assert weights is None and report["status"] == "NO_NORMALIZED_KERNEL_ON_THIS_SUPPORT"
    cases.append("inconsistent_normalization_rejected")
    report, weights = normalized_kernel([[1], [-1], [0]], [F(1), F(1), F(2)])
    assert weights == [F(1, 4), F(1, 4), F(1, 2)] and report["free_variables"] == 1
    cases.append("rank_deficient_free_coordinate_preserves_declared_seed")
    report, weights = normalized_kernel([[0, 1], [0, -1]], [F(1), F(1)])
    assert weights == [F(1, 2), F(1, 2)]
    cases.append("zero_equation_and_row_pivoting")
    rng = random.Random(20261202)
    for dimension in range(1, 12):
        matrix = [[F(rng.randrange(-100, 101), 1 << rng.randrange(0, 12))
                   for _ in range(dimension)] for _ in range(dimension)]
        closing = [-sum((row[j] for row in matrix), F(0)) for j in range(dimension)]
        rows = matrix + [closing]
        report, weights = normalized_kernel(rows, [F(1)] * len(rows))
        assert weights is not None and strict_terminal_witness(rows, weights)
        assert weights == [F(1, dimension + 1)] * (dimension + 1)
    cases.append("eleven_dyadic_dense_exact_reference_kernels")
    print(json.dumps({"pass": True, "cases": cases, "model_calls": 0, "solver_calls": 0}))


if __name__ == "__main__":
    main()
