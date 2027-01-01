"""Finite-utility-specific refusals; no candidate import at module load."""
from fractions import Fraction as F
import json


def callbacks(field, heads, states):
    base = heads["three_observe"]
    utilities = ((F(1), F(0)), (F(0), F(1)), (F(3, 5), F(3, 5)))
    out = []

    def task(rows):
        return field.Task(F(1, 2), F(3, 4), F(1, 8), rows)

    bad_rows = [
        ("empty-utilities", ()),
        ("seventeen-utilities", utilities[:1] * 17),
        ("mutable-utilities", list(utilities)),
        ("mutable-utility-row", ([F(1), F(0)],)),
        ("short-utility-row", ((F(1),),)),
        ("long-utility-row", ((F(1), F(0), F(0)),)),
        ("integer-utility", ((1, F(0)),)),
        ("float-utility", ((0.5, F(0)),)),
        ("bool-utility", ((True, F(0)),)),
        ("string-utility", (("1/1", F(0)),)),
        ("wide-utility", ((F(1, 2**32), F(0)),)),
    ]
    for name, rows in bad_rows:
        out.append((name, lambda rows=rows: task(rows)))
    budgets = [
        ("utility-internal-budget", utilities, {"max_internal": 1}),
        ("utility-grid-budget", utilities, {"max_grid_steps": 0}),
        ("utility-difference-budget",
         ((F(2**31), F(-2**31)), (F(-2**31), F(2**31))), {"max_fraction_bits": 32}),
        ("utility-policy-budget", utilities, {"max_policy_evaluations": 1}),
    ]
    for name, rows, options in budgets:
        out.append((name, lambda rows=rows, options=options:
                    field.compile_head(task(rows), field.Profile(**options))))

    def altered(kind):
        raw = json.loads(base.payload)
        if kind == "utility-missing":
            del raw["task"]["terminal_utilities"]
        elif kind == "utility-empty":
            raw["task"]["terminal_utilities"] = []
        elif kind == "utility-short-row":
            raw["task"]["terminal_utilities"] = [["1/1"]]
        elif kind == "utility-change":
            raw["task"]["terminal_utilities"][0][0] = "2/1"
        elif kind == "utility-action-order":
            raw["task"]["terminal_action_order"].reverse()
        elif kind == "readout-order":
            raw["readout_order"].reverse()
        elif kind == "extra-action":
            raw["task"]["terminal_utilities"].append(["0/1", "0/1"])
        elif kind == "wrong-value":
            raw["rows"][raw["initial_state"]]["value"] = "0/1"
        elif kind == "weight":
            raw["rows"][raw["initial_state"]]["weights"][0] = "1/1"
        elif kind == "action":
            raw["rows"][raw["initial_state"]]["action"] = True
        elif kind == "old-schema":
            raw["schema"] = "hepta.arbitrary-prior-stopping.v1"
        elif kind == "extra-field":
            raw["extra"] = 0
        return field.LoadedHead(field.canonical(raw))

    for kind in ("utility-missing", "utility-empty", "utility-short-row", "utility-change",
                 "utility-action-order", "readout-order", "extra-action", "wrong-value",
                 "weight", "action", "old-schema", "extra-field"):
        out.append(("payload-" + kind, lambda kind=kind: altered(kind)))

    transforms = [
        ("transform-zero-scale", F(0), (F(0), F(0)), base.payload),
        ("transform-negative-scale", F(-1), (F(0), F(0)), base.payload),
        ("transform-bool-scale", True, (F(0), F(0)), base.payload),
        ("transform-integer-scale", 2, (F(0), F(0)), base.payload),
        ("transform-float-scale", 2.0, (F(0), F(0)), base.payload),
        ("transform-mutable-offsets", F(2), [F(0), F(0)], base.payload),
        ("transform-short-offsets", F(2), (F(0),), base.payload),
        ("transform-bool-offset", F(2), (True, F(0)), base.payload),
        ("transform-wide-scale", F(1, 2**32), (F(0), F(0)), base.payload),
        ("transform-identity", F(1), (F(0), F(0)), base.payload),
        ("transform-task-width", F(2**32 - 1), (F(1), F(0)), base.payload),
        ("transform-invalid-parent", F(2), (F(0), F(0)), b"{}"),
    ]
    for name, scale, offsets, payload in transforms:
        out.append((name, lambda scale=scale, offsets=offsets, payload=payload:
                    field.transform_objective(payload, scale, offsets)))
    out.append(("child-rejects-parent-state",
                lambda: heads["negative_shift"].forward(states["three_observe"])))
    out.append(("parent-rejects-child-state",
                lambda: base.forward(states["negative_shift"])))
    if len(out) != 41 or len({name for name, _ in out}) != 41:
        raise AssertionError("frozen finite-utility negative count")
    return out
