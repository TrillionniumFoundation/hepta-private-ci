#!/usr/bin/env python3
"""Exact bounded reference for frozen linear readout edits.

Solve min ||D||_F subject to D F = 0 and D X = Y over the rationals.
Inputs are integers or rational strings, never implicitly rounded floats.
This reference neither installs a model nor proves F contains every future
protected feature of a nonlinear or floating-point system.
"""
import argparse
import json
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Iterable

Q = Fraction


def rational(value: object) -> Q:
    if isinstance(value, bool) or not isinstance(value, (int, str, Q)):
        raise TypeError("exact values must be integers, rational strings, or Fraction")
    return Q(value)


@dataclass(frozen=True)
class Matrix:
    rows: tuple[tuple[Q, ...], ...]
    ncols: int

    def __post_init__(self) -> None:
        if self.ncols < 0 or any(len(row) != self.ncols for row in self.rows):
            raise ValueError("inconsistent matrix shape")

    @property
    def nrows(self) -> int:
        return len(self.rows)

    @classmethod
    def parse(cls, rows: Iterable[Iterable[object]], name: str) -> "Matrix":
        values = tuple(tuple(rational(v) for v in row) for row in rows)
        if not values:
            raise ValueError(f"{name} must have at least one row")
        return cls(values, len(values[0]))

    @classmethod
    def zero(cls, nrows: int, ncols: int) -> "Matrix":
        return cls(tuple(tuple(Q(0) for _ in range(ncols)) for _ in range(nrows)), ncols)

    @classmethod
    def eye(cls, size: int) -> "Matrix":
        return cls(tuple(tuple(Q(i == j) for j in range(size)) for i in range(size)), size)

    def transpose(self) -> "Matrix":
        return Matrix(tuple(tuple(self.rows[i][j] for i in range(self.nrows))
                            for j in range(self.ncols)), self.nrows)

    def multiply(self, other: "Matrix") -> "Matrix":
        if self.ncols != other.nrows:
            raise ValueError("matrix product shape mismatch")
        return Matrix(tuple(tuple(sum((self.rows[i][k] * other.rows[k][j]
                                       for k in range(self.ncols)), Q(0))
                                  for j in range(other.ncols))
                            for i in range(self.nrows)), other.ncols)

    def subtract(self, other: "Matrix") -> "Matrix":
        if (self.nrows, self.ncols) != (other.nrows, other.ncols):
            raise ValueError("matrix difference shape mismatch")
        return Matrix(tuple(tuple(a - b for a, b in zip(ar, br))
                            for ar, br in zip(self.rows, other.rows)), self.ncols)

    def columns(self, indices: list[int]) -> "Matrix":
        return Matrix(tuple(tuple(row[j] for j in indices) for row in self.rows), len(indices))

    def encoded(self) -> list[list[str]]:
        return [[str(v) for v in row] for row in self.rows]

    def is_zero(self) -> bool:
        return all(v == 0 for row in self.rows for v in row)

    def squared_norm(self) -> Q:
        return sum((v * v for row in self.rows for v in row), Q(0))


def _pivot_columns(a: Matrix) -> list[int]:
    work = [list(row) for row in a.rows]
    pivot_row = 0
    indices: list[int] = []
    for col in range(a.ncols):
        selected = next((i for i in range(pivot_row, a.nrows) if work[i][col]), None)
        if selected is None:
            continue
        work[pivot_row], work[selected] = work[selected], work[pivot_row]
        scale = work[pivot_row][col]
        work[pivot_row] = [v / scale for v in work[pivot_row]]
        for i in range(pivot_row + 1, a.nrows):
            coefficient = work[i][col]
            if coefficient:
                work[i] = [v - coefficient * p for v, p in zip(work[i], work[pivot_row])]
        indices.append(col)
        pivot_row += 1
        if pivot_row == a.nrows:
            break
    return indices


def _inverse(a: Matrix) -> Matrix:
    if a.nrows != a.ncols:
        raise ValueError("inverse requires a square matrix")
    n = a.nrows
    eye = Matrix.eye(n)
    work = [list(a.rows[i] + eye.rows[i]) for i in range(n)]
    for col in range(n):
        selected = next((i for i in range(col, n) if work[i][col]), None)
        if selected is None:
            raise ValueError("singular matrix")
        work[col], work[selected] = work[selected], work[col]
        scale = work[col][col]
        work[col] = [v / scale for v in work[col]]
        for i in range(n):
            if i != col:
                coefficient = work[i][col]
                if coefficient:
                    work[i] = [v - coefficient * p for v, p in zip(work[i], work[col])]
    return Matrix(tuple(tuple(row[n:]) for row in work), n)


def _left_inverse(basis: Matrix) -> Matrix:
    bt = basis.transpose()
    return _inverse(bt.multiply(basis)).multiply(bt)


def _inputs(f_rows, x_rows, y_rows) -> tuple[Matrix, Matrix, Matrix]:
    f = Matrix.parse(f_rows, "F")
    x = Matrix.parse(x_rows, "X")
    y = Matrix.parse(y_rows, "Y")
    if f.nrows != x.nrows or x.ncols != y.ncols:
        raise ValueError("require F[d,p], X[d,n], Y[r,n]")
    return f, x, y


def _budget(value: object | None) -> Q | None:
    if value is None:
        return None
    result = rational(value)
    if result < 0:
        raise ValueError("squared norm budget must be nonnegative")
    return result


def solve_edit(f_rows, x_rows, y_rows, *, budget_squared: object | None = None) -> dict:
    """Return the exact minimum or an explicit inconsistent target relation.

    F and X contain column features; Y contains desired output increments.
    The budget bounds the squared Frobenius norm of the whole update.
    Returning an update never grants adoption.
    """
    f, x, y = _inputs(f_rows, x_rows, y_rows)
    budget = _budget(budget_squared)
    d = f.nrows
    f_indices = _pivot_columns(f)
    b = f.columns(f_indices)
    b_left = _left_inverse(b)
    p = Matrix.eye(d).subtract(b.multiply(b_left))
    z = p.multiply(x)
    z_indices = _pivot_columns(z)
    s = z.columns(z_indices)
    s_left = _left_inverse(s)
    delta = y.columns(z_indices).multiply(s_left)
    residual = y.subtract(delta.multiply(z))
    result = {
        "schema": "hepta.research.exact-protected-edit.v1",
        "shape": {"d": d, "p": f.ncols, "n": x.ncols, "r": y.nrows},
        "protected_rank": len(f_indices),
        "editable_dimensions_per_output": d - len(f_indices),
        "projected_target_rank": len(z_indices),
        "free_dimensions_after_targets_per_output": d - len(f_indices) - len(z_indices),
        "budget_squared": None if budget is None else str(budget),
        "budget_checked": budget is not None,
        "arithmetic": "exact-rational-frozen-linear-readout",
        "adoption_performed": False,
    }
    if not residual.is_zero():
        bad_col = next(j for j in range(y.ncols)
                       if any(residual.rows[i][j] for i in range(y.nrows)))
        relation = [Q(int(j == bad_col)) for j in range(x.ncols)]
        coordinates = s_left.multiply(z)
        for k, j in enumerate(z_indices):
            relation[j] -= coordinates.rows[k][bad_col]
        v = Matrix(tuple((q,) for q in relation), 1)
        protected_coefficients = [Q(0) for _ in range(f.ncols)]
        bx = b_left.multiply(x.multiply(v))
        for k, j in enumerate(f_indices):
            protected_coefficients[j] = bx.rows[k][0]
        c = Matrix(tuple((q,) for q in protected_coefficients), 1)
        contradiction = y.multiply(v)
        if x.multiply(v) != f.multiply(c) or contradiction.is_zero():
            raise ArithmeticError("internal infeasibility witness validation failed")
        result.update(
            status="constraints_infeasible", constraints_feasible=False,
            minimum_norm_squared=None, delta=None, within_budget=None,
            witness={"target_relation": [str(q) for q in relation],
                     "protected_relation": [str(q) for q in protected_coefficients],
                     "nonzero_target_change": contradiction.encoded(),
                     "identity": "X v = F c and Y v != 0"},
        )
        return result
    if not delta.multiply(f).is_zero() or delta.multiply(x) != y:
        raise ArithmeticError("internal primal validation failed")
    minimum = delta.squared_norm()
    within = None if budget is None else minimum <= budget
    result.update(
        status="budget_exceeded" if within is False else "feasible",
        constraints_feasible=True, minimum_norm_squared=str(minimum),
        delta=delta.encoded(), within_budget=within, witness=None,
    )
    return result


def verify_stored_edit(f_rows, x_rows, y_rows, old_stored_rows, new_stored_rows,
                       *, budget_squared: object | None = None) -> dict:
    """Check effective stored weights, not a proposed or rounded delta alone.

    Callers supply exact rational values of the stored old/new weights.
    These checks concern frozen rational equations; floating-point execution
    order and a complete protected future set need separate checks.
    """
    f, x, y = _inputs(f_rows, x_rows, y_rows)
    old = Matrix.parse(old_stored_rows, "old stored weights")
    new = Matrix.parse(new_stored_rows, "new stored weights")
    if (old.nrows, old.ncols) != (y.nrows, f.nrows):
        raise ValueError("stored weights must have shape [r,d]")
    delta = new.subtract(old)
    budget = _budget(budget_squared)
    protection = delta.multiply(f)
    target = delta.multiply(x).subtract(y)
    norm = delta.squared_norm()
    within = None if budget is None else norm <= budget
    passed = protection.is_zero() and target.is_zero() and within is not False
    return {
        "schema": "hepta.research.stored-protected-edit-check.v1",
        "effective_delta": delta.encoded(), "protection_residual": protection.encoded(),
        "target_residual": target.encoded(), "norm_squared": str(norm),
        "within_budget": within, "candidate_passed": passed,
        "quantized_domain_global_feasibility": "not_assessed",
        "adoption_performed": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSON with F, X, Y and optional budget_squared")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    payload = json.loads(args.input.read_text())
    result = solve_edit(payload["F"], payload["X"], payload["Y"],
                        budget_squared=payload.get("budget_squared"))
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output is None:
        print(rendered, end="")
    else:
        args.output.write_text(rendered)


if __name__ == "__main__":
    main()
