"""Independent batch normal-equation oracle plus finite recurrence fixtures."""
import argparse
import json
import random
from fractions import Fraction as F
from pathlib import Path

from online_ridge import OnlineRidge, Row


def require(condition, message):
    if not condition:
        raise ValueError(message)


def matrix(values):
    return [[F(v) for v in row] for row in values]


def transpose(a):
    return [list(row) for row in zip(*a)]


def multiply(a, b):
    return [[sum((x * y for x, y in zip(row, col)), F(0))
             for col in zip(*b)] for row in a]


def solve(a, b):
    """Separate exact Gauss-Jordan batch solve; no recurrence formula."""
    n = len(a)
    width = len(b[0])
    augmented = [list(a[i]) + list(b[i]) for i in range(n)]
    for j in range(n):
        pivot = next((i for i in range(j, n) if augmented[i][j]), None)
        require(pivot is not None, "singular batch oracle")
        augmented[j], augmented[pivot] = augmented[pivot], augmented[j]
        scale = augmented[j][j]
        augmented[j] = [v / scale for v in augmented[j]]
        for i in range(n):
            if i != j:
                scale = augmented[i][j]
                augmented[i] = [u - scale * v
                                for u, v in zip(augmented[i], augmented[j])]
    return [row[n:n + width] for row in augmented]


def batch(anchor, regularizer, rows):
    """Rebuild A and C directly from the current explicit row multiset."""
    k, d = len(anchor), len(anchor[0])
    a = [[regularizer * (i == j) for j in range(d)] for i in range(d)]
    c = [[regularizer * anchor[o][j] for j in range(d)] for o in range(k)]
    for row in rows:
        for i in range(d):
            for j in range(d):
                a[i][j] += row.x[i] * row.x[j]
        for o in range(k):
            for j in range(d):
                c[o][j] += row.y[o] * row.x[j]
    identity = matrix([[i == j for j in range(d)] for i in range(d)])
    inverse = solve(a, identity)
    weights = transpose(solve(a, transpose(c)))
    return a, c, inverse, weights, identity


def serial(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, Row):
        return {name: serial(getattr(value, name))
                for name in ("row_id", "source_id", "x", "y")}
    if isinstance(value, dict):
        return {key: serial(item) for key, item in sorted(value.items())}
    if isinstance(value, (tuple, list)):
        return [serial(item) for item in value]
    return value


def snapshot(model):
    return serial({"P": model.P, "W": model.W, "rows": model.rows,
                   "anchor": model.anchor, "regularizer": model.regularizer})


def fixtures():
    def row(i, source, x, y):
        return Row(i, source, tuple(map(F, x)), tuple(map(F, y)))
    return [
        ("scalar", matrix([[F(1, 3)]]), F(1), [
            row("r0", "source-a", [1], [1]),
            row("r1", "source-b", [1], [1]),
            row("r2", "source-a", [2], [0]),
            row("r3", "source-c", [-1], [2]),
        ]),
        ("two-output", matrix([[F(1, 3), F(-1, 5)], [0, F(2, 7)]]), F(3, 8), [
            row("r0", "source-a", [1, 0], [1, 0]),
            row("r1", "source-b", [0, 1], [0, 1]),
            row("r2", "source-a", [1, 1], [1, 0]),
            row("r3", "source-c", [-2, 1], [0, 1]),
            row("r4", "source-c", [F(1, 2), F(-3, 2)], [1, 1]),
        ]),
        ("rank-deficient-with-intercept", matrix([[0, 0, 0], [0, 0, 0]]), F(1, 4), [
            row("r0", "source-a", [1, 1, 0], [1, 0]),
            row("r1", "source-b", [1, -1, 0], [0, 1]),
            row("r2", "source-a", [1, 0, 1], [1, 0]),
            row("r3", "source-c", [1, 0, -1], [0, 1]),
            row("r4", "source-c", [1, 2, 3], [1, 0]),
            row("r5", "source-d", [1, 2, 3], [0, 1]),
        ]),
    ]


def recurrence_fixtures():
    records, rejections = [], []
    add_count = remove_count = source_groups = 0
    for name, anchor, regularizer, rows in fixtures():
        shuffled = list(rows)
        random.Random(620221).shuffle(shuffled)
        final_weights = None
        for order_id, order in enumerate((rows, list(reversed(rows)), shuffled)):
            model = OnlineRidge(anchor, regularizer)
            def check(event, denominators=()):
                a, c, p, w, identity = batch(anchor, regularizer, model.rows.values())
                require(model.P == p, "recurrence inverse differs from independent batch")
                require(model.W == w, "recurrence weights differ from independent batch")
                require(multiply(model.P, a) == identity, "left inverse residual")
                require(multiply(a, model.P) == identity, "right inverse residual")
                require(multiply(model.W, a) == c, "normal equation residual")
                records.append(serial({
                    "fixture": name, "order": order_id, "event": event,
                    "row_ids": sorted(model.rows), "P": model.P, "W": model.W,
                    "denominators": denominators,
                }))
            check("initial")
            for row in order:
                denominator = model.add(row)
                require(denominator >= 1, "addition denominator lower bound")
                add_count += 1
                check("add:" + row.row_id, [denominator])
            if final_weights is None:
                final_weights = [row[:] for row in model.W]
            require(model.W == final_weights, "order-dependent exact final objective")
            bad_actions = [
                ("duplicate-row", lambda: model.add(order[0])),
                ("unknown-row", lambda: model.remove("missing")),
                ("unknown-source", lambda: model.remove_source("missing")),
                ("wrong-dimension", lambda: model.add(
                    Row("bad-shape", "source-z", (F(0),) * (model.d + 1),
                        (F(0),) * model.k))),
            ]
            for label, action in bad_actions:
                before = snapshot(model)
                try:
                    action()
                except ValueError:
                    pass
                else:
                    raise ValueError("invalid operation accepted: " + label)
                require(snapshot(model) == before, "rejection mutated local state")
                rejections.append({"fixture": name, "order": order_id, "case": label})
            source_rows = [row for row in rows if row.source_id == "source-a"]
            removed, denominators = model.remove_source("source-a")
            require(removed == tuple(sorted(row.row_id for row in source_rows)), "source members")
            require(all(0 < v <= 1 for v in denominators), "source removal denominators")
            remove_count += len(removed)
            source_groups += 1
            check("remove-source:source-a", denominators)
            for row in reversed(source_rows):
                denominator = model.add(row)
                add_count += 1
                check("restore-instance:" + row.row_id, [denominator])
            for row in reversed(order):
                denominator = model.remove(row.row_id)
                bound = regularizer / (regularizer + sum(x * x for x in row.x))
                require(bound <= denominator <= 1, "deletion denominator lower bound")
                remove_count += 1
                check("remove:" + row.row_id, [denominator])
            require(model.W == anchor and not model.rows, "empty state must restore fixed anchor")
    return {
        "fixtures": 3, "orders_per_fixture": 3, "state_checks": len(records),
        "row_additions": add_count, "row_removals": remove_count,
        "atomic_source_groups": source_groups,
        "unchanged_rejection_checks": len(rejections),
        "rejections": rejections, "states": records,
    }


def round_even(value):
    quotient, remainder = divmod(value.numerator, value.denominator)
    twice = 2 * remainder
    return quotient + (twice > value.denominator or
                       (twice == value.denominator and quotient % 2 != 0))


def counterexamples():
    s = 1 << 24
    regularizer = F(1, s)
    inverse = 1 / (regularizer + 64)
    rounded_inverse = F(round_even(inverse * s), s)
    exact_denominator = 1 - 64 * inverse
    rounded_denominator = 1 - 64 * rounded_inverse
    require(rounded_inverse == F(1, 64), "Q24 inverse rounding")
    require(exact_denominator == F(1, 64 * s + 1), "exact positive downdate denominator")
    require(rounded_denominator == 0, "rounded inverse must lose positive remainder")
    require(round_even(exact_denominator * s) == 0, "denominator itself rounds to zero")
    v = inverse * 8
    require(inverse + v * v / exact_denominator == s, "exact downdate restores prior inverse")
    fixed = F(2, 3)
    new_only_moving = (1 + F(1, 2)) / 2
    all_rows_moving = (2 + F(1, 2)) / 3
    require(new_only_moving == F(3, 4) and all_rows_moving == F(5, 6), "moving anchor example")
    # Equal weights do not identify the inverse/accumulated normal equations.
    require(F(1, 2) == F(2, 4), "same published head")
    after_a, after_b = F(1, 3), F(2, 5)
    require(after_a != after_b, "different histories must lead to different next updates")
    return serial({
        "q24_inverse_only_removal": {
            "S": s, "lambda": regularizer, "x": 8, "P": inverse,
            "rounded_P": rounded_inverse, "exact_denominator": exact_denominator,
            "rounded_inverse_denominator": rounded_denominator,
            "rounded_exact_denominator_q24_integer": round_even(exact_denominator * s),
            "exact_remaining_inverse": F(s),
        },
        "moving_anchor": {
            "first_head": F(1, 2), "fixed_anchor_two_rows": fixed,
            "new_row_only_moving_anchor": new_only_moving,
            "all_rows_moving_anchor": all_rows_moving,
        },
        "same_head_different_history": {
            "history_a": {"A": F(2), "C": F(1), "W": F(1, 2)},
            "history_b": {"A": F(4), "C": F(2), "W": F(1, 2)},
            "next_row": {"x": 1, "y": 0},
            "next_W_a": after_a, "next_W_b": after_b,
        },
    })


def result():
    return {
        "schema": "hepta.fixed-anchor-ridge.diagnostic.v1",
        "scope": "exact-rational fixed-coordinate linear readout; not production permission or unlearning",
        "recurrence": recurrence_fixtures(),
        "counterexamples": counterexamples(),
    }


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--output", type=Path)
    group.add_argument("--verify", type=Path)
    args = parser.parse_args()
    report = result()
    if args.verify:
        require(json.loads(args.verify.read_text()) == report, "stored result differs from recomputation")
    else:
        args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    concise = {k: v for k, v in report["recurrence"].items() if k not in ("states", "rejections")}
    print(json.dumps({"status": "PASS", **concise}, sort_keys=True))


if __name__ == "__main__":
    main()
