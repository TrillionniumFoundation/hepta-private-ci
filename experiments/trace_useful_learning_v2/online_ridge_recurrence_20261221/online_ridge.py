"""Exact-arithmetic diagnostic for a fixed-anchor linear ridge objective.

This module is not a production owner, an authorization check, or a native
fixed-point solver. Row/source IDs provide local multiplicity bookkeeping.
"""
from dataclasses import dataclass
from fractions import Fraction as F


def exact(value):
    if not isinstance(value, (int, F)) or isinstance(value, bool):
        raise TypeError("diagnostic accepts only integers or exact Fractions")
    return F(value)


@dataclass(frozen=True)
class Row:
    row_id: str
    source_id: str
    x: tuple
    y: tuple


def dot(left, right):
    return sum((a * b for a, b in zip(left, right)), F(0))


class OnlineRidge:
    """Keep one fixed lambda and data-independent anchor across all updates."""

    def __init__(self, anchor, regularizer):
        self.anchor = tuple(tuple(exact(v) for v in row) for row in anchor)
        self.regularizer = exact(regularizer)
        self.k = len(self.anchor)
        self.d = len(self.anchor[0]) if self.k else 0
        if self.regularizer <= 0 or not self.d or any(
            len(row) != self.d for row in self.anchor
        ):
            raise ValueError("positive regularizer and nonempty rectangular anchor required")
        self.P = [
            [F(i == j) / self.regularizer for j in range(self.d)]
            for i in range(self.d)
        ]
        self.W = [list(row) for row in self.anchor]
        self.rows = {}

    def _row(self, row):
        if not isinstance(row, Row):
            raise TypeError("Row required")
        if not isinstance(row.row_id, str) or not row.row_id:
            raise ValueError("row ID required")
        if not isinstance(row.source_id, str) or not row.source_id:
            raise ValueError("source ID required")
        x, y = tuple(map(exact, row.x)), tuple(map(exact, row.y))
        if len(x) != self.d or len(y) != self.k:
            raise ValueError("fixed feature and target coordinates required")
        return Row(row.row_id, row.source_id, x, y)

    def _proposal(self, row, sign):
        # Every value below uses the same pre-update P and W.
        v = [dot(p, row.x) for p in self.P]
        denominator = 1 + sign * dot(row.x, v)
        if denominator <= 0:
            raise ArithmeticError("positive-definite update lost; state unchanged")
        residual = [row.y[a] - dot(self.W[a], row.x) for a in range(self.k)]
        next_p = [
            [self.P[i][j] - sign * v[i] * v[j] / denominator
             for j in range(self.d)] for i in range(self.d)
        ]
        next_w = [
            [self.W[a][j] + sign * residual[a] * v[j] / denominator
             for j in range(self.d)] for a in range(self.k)
        ]
        return next_p, next_w, denominator

    def add(self, row):
        row = self._row(row)
        if row.row_id in self.rows:
            raise ValueError("duplicate row instance")
        next_p, next_w, denominator = self._proposal(row, 1)
        self.P, self.W = next_p, next_w
        self.rows[row.row_id] = row
        return denominator

    def remove(self, row_id):
        if row_id not in self.rows:
            raise ValueError("unknown row instance")
        row = self.rows[row_id]
        next_p, next_w, denominator = self._proposal(row, -1)
        self.P, self.W = next_p, next_w
        del self.rows[row_id]
        return denominator

    def remove_source(self, source_id):
        ids = sorted(row.row_id for row in self.rows.values()
                     if row.source_id == source_id)
        if not ids:
            raise ValueError("unknown source")
        # Atomic local group deletion; this does not authenticate a withdrawal.
        candidate = OnlineRidge(self.anchor, self.regularizer)
        candidate.P = [row[:] for row in self.P]
        candidate.W = [row[:] for row in self.W]
        candidate.rows = dict(self.rows)
        denominators = [candidate.remove(row_id) for row_id in ids]
        self.P, self.W, self.rows = candidate.P, candidate.W, candidate.rows
        return tuple(ids), tuple(denominators)
