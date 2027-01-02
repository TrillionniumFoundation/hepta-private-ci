"""Bounded exact input semantics; no model evaluation or file access at import."""
from fractions import Fraction as F

from finite_common import (
    Field, Task, ZERO, ONE, INPUT_BITS, SAVED_BITS,
    MAX_K, MAX_V, MAX_D, MAX_N, budget_only,
)


def validate_field(field, budget, initial=False):
    b = budget_only(budget)
    b.check(type(field) is Field, "field_type")
    b.check(type(field.H) is tuple and 1 <= len(field.H) <= MAX_D, "H_rows")
    b.check(type(field.H[0]) is tuple, "H_row_type")
    d, V = len(field.H), len(field.H[0])
    b.check(1 <= V <= MAX_V, "classes")
    b.check(type(field.B) is tuple and 1 <= len(field.B) <= MAX_K, "B_rows")
    K = len(field.B)
    b.check(type(field.beta) is tuple and len(field.beta) == K, "beta_shape")
    for row in field.H:
        b.check(type(row) is tuple and len(row) == V, "H_shape")
        for value in row:
            b.number(value, INPUT_BITS)
    for value in (field.T, field.sigma, field.nu, field.delta):
        b.number(value, INPUT_BITS)
        b.check(b.cmp(value, ZERO) > 0, "positive_physical_parameter")
    b.check(b.cmp(field.delta, b.div(ONE, b.fraction(V))) < 0, "simplex_floor")
    den = field.delta.denominator
    b.check(den & (den - 1) == 0, "dyadic_delta")
    cap = INPUT_BITS if initial else SAVED_BITS
    grid = den.bit_length() - 1
    for value in field.beta:
        b.number(value, cap)
    for row in field.B:
        b.check(type(row) is tuple and len(row) == V, "B_shape")
        for value in row:
            b.number(value, cap)
            b.check(b.cmp(value, field.delta) >= 0, "B_below_floor")
            den = value.denominator
            b.check(den & (den - 1) == 0, "dyadic_B")
            grid = max(grid, den.bit_length() - 1)
        b.check(b.cmp(b.total(row), ONE) == 0, "B_row_sum")
    return {"K": K, "V": V, "d": d, "alignment_bits": grid}


def validate_task(task, field, budget):
    b = budget_only(budget)
    b.check(type(task) is Task, "task_type")
    K, V, d = len(field.B), len(field.B[0]), len(field.H)
    b.check(type(task.xs) is tuple and 1 <= len(task.xs) <= MAX_N, "training_rows")
    N = len(task.xs)
    b.check(type(task.labels) is tuple and len(task.labels) == N, "labels_shape")
    b.check(type(task.weights) is tuple and len(task.weights) == N, "weights_shape")
    b.check(type(task.box) is tuple and len(task.box) == d, "box_shape")
    for row, label, weight in zip(task.xs, task.labels, task.weights):
        b.check(type(row) is tuple and len(row) == d, "x_shape")
        for value in row:
            b.number(value, INPUT_BITS)
        b.check(type(label) is int and 0 <= label < V, "label")
        b.number(weight, INPUT_BITS)
        b.check(b.cmp(weight, ZERO) >= 0, "negative_weight")
    for value in task.box:
        b.number(value, INPUT_BITS)
        b.check(b.cmp(value, ZERO) >= 0, "negative_box_radius")
    for value in (task.c, task.retention, task.epsilon):
        b.number(value, INPUT_BITS)
        b.check(b.cmp(value, ZERO) > 0, "positive_task_parameter")
    b.check(b.cmp(task.retention, task.c) < 0 and b.cmp(task.c, ONE) < 0,
            "retention_order")
    return {"K": K, "V": V, "d": d, "N": N, "W": b.total(task.weights)}


def fixed_match(initial, parent, budget):
    b = budget_only(budget)
    b.check(initial.H == parent.H and initial.T == parent.T
            and initial.sigma == parent.sigma and initial.nu == parent.nu
            and initial.delta == parent.delta, "fixed_physical_identity")
    b.check(len(initial.B) == len(parent.B)
            and len(initial.B[0]) == len(parent.B[0]), "fixed_dimensions")


def coordinates(field, task, budget):
    b = budget_only(budget)
    lam = b.div(b.mul(field.sigma, field.sigma), field.nu)
    V = len(field.B[0])
    columns = tuple(tuple(row[v] for row in field.H) for v in range(V))
    z = tuple(tuple(b.div(b.dot(column, x), lam) for column in columns)
              for x in task.xs)
    return lam, z
