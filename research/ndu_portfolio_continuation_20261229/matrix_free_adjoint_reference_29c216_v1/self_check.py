"""Independent dense checks of the exact sparse reference.

Running this file is a future, explicit action. It has NOT been run as part of
the source-only package. Dense expectations use RAW edges, not prepared rows
or the reference transpose action. No model, native library or HIA is used.
"""
from dataclasses import asdict, is_dataclass, FrozenInstanceError
from fractions import Fraction
import json

import matrix_free_adjoint as ref

Q = Fraction
Z, O = Q(0), Q(1)
CHECK_COUNT = 0


def ensure(condition, label):
    global CHECK_COUNT
    if not condition:
        raise AssertionError(label)
    CHECK_COUNT += 1


def wire(value):
    if type(value) is Q:
        return str(value.numerator) + "/" + str(value.denominator)
    if type(value) in (str, int, bool) or value is None:
        return value
    if type(value) is float:
        return {"rejected_type": "float", "exact_hex": value.hex()}
    if is_dataclass(value):
        return wire(asdict(value))
    if type(value) in (list, tuple):
        return [wire(x) for x in value]
    if type(value) is dict:
        return {str(k): wire(v) for k, v in value.items()}
    raise TypeError("unregistered output type")


def dense_from_raw(rows):
    size = len(rows)
    matrix = [[Z for _ in range(size)] for _ in range(size)]
    for i, row in enumerate(rows):
        for child, weight in row.edges:
            matrix[i][child] += Q(weight)
    return matrix


def transpose(matrix):
    return [list(column) for column in zip(*matrix)]


def identity_minus(matrix):
    return [[Q(int(i == j)) - matrix[i][j] for j in range(len(matrix))]
            for i in range(len(matrix))]


def dense_solve(matrix, rhs):
    """Independent exact Gauss-Jordan elimination, with row pivoting."""
    size = len(rhs)
    augmented = [list(row) + [rhs[i]] for i, row in enumerate(matrix)]
    for column in range(size):
        pivot = next((i for i in range(column, size)
                      if augmented[i][column] != Z), None)
        if pivot is None:
            raise AssertionError("unexpected singular admitted system")
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        divisor = augmented[column][column]
        augmented[column] = [x / divisor for x in augmented[column]]
        for i in range(size):
            if i == column:
                continue
            factor = augmented[i][column]
            augmented[i] = [a - factor * b
                            for a, b in zip(augmented[i], augmented[column])]
    return tuple(row[-1] for row in augmented)


def dense_action(matrix, values):
    return tuple(sum((a * b for a, b in zip(row, values)), Z) for row in matrix)


def dense_layer_iteration(matrix, rows, nu, n):
    """Independent full-vector Neumann iteration on each raw fuel layer."""
    answer = [Z] * len(rows)
    inflows = {}
    for fuel in sorted({row.fuel for row in rows}, reverse=True):
        ids = [i for i, row in enumerate(rows) if row.fuel == fuel]
        u = tuple(nu[j] + sum(
            (matrix[i][j] * answer[i] for i, row in enumerate(rows)
             if row.fuel > fuel), Z) for j in ids)
        inflows[fuel] = u
        nonzero_block = any(matrix[i][j] != Z for i in ids for j in ids)
        if not nonzero_block:
            x = u
        else:
            x = (Z,) * len(ids)
            for _ in range(n):
                x = tuple(u[j] + sum(
                    (matrix[i][ids[j]] * x[k] for k, i in enumerate(ids)), Z)
                          for j in range(len(ids)))
        for i, value in zip(ids, x):
            answer[i] = value
    return tuple(answer), inflows


def examples():
    R = ref.Row
    return (
        ("stop_only", [R(0, "Stop", ())], Z, (O,), (1, 4)),
        ("zero_flow_multiple_fuel",
         [R(7, "Reset", ((1, 1),)),
          R(0, "Flow", ((1, 0), (2, 0))), R(0, "Stop", ())],
         Q(3, 4), (Q(1, 2), Q(1, 3), Q(1, 6)), (1, 5, ref.MAX_COUNT)),
        ("sharp_flow_tail", [R(0, "Flow", ((0, Q(3, 4)),))],
         Q(3, 4), (O,), (1, 2, 5)),
        ("sharp_reset_propagation",
         [R(3, "Reset", ((1, 1),)), R(2, "Reset", ((2, 1),)),
          R(1, "Reset", ((3, 1),)), R(0, "Flow", ((3, Q(1, 2)),))],
         Q(1, 2), (O, Z, Z, Z), (1, 2, 5)),
        ("duplicates_and_multiple_fuel_seed",
         [R(2, "Flow", ((1, Q(1, 4)), (1, Q(1, 4)), (2, Q(1, 4)))),
          R(2, "Reset", ((3, Q(1, 2)), (3, Q(1, 2)))),
          R(2, "Stop", ()),
          R(0, "Flow", ((3, Q(1, 4)), (4, Q(1, 4)))),
          R(0, "Stop", ())],
         Q(3, 4), (Q(1, 3), Z, Q(1, 6), Q(1, 3), Q(1, 6)), (1, 2, 5)),
        ("gapped_fuel", [R(1_000_000, "Reset", ((1, 1),)), R(0, "Stop", ())],
         Z, (Q(1, 4), Q(3, 4)), (1, 5)),
        ("same_layer_cycle",
         [R(0, "Flow", ((1, Q(1, 2)), (2, Q(1, 4)))),
          R(0, "Flow", ((0, Q(1, 4)), (2, Q(1, 4)))),
          R(0, "Stop", ())],
         Q(3, 4), (Q(1, 2), Q(1, 4), Q(1, 4)), (1, 2, 5)),
        ("kappa_zero_n_one",
         [R(1, "Flow", ((0, 0),)), R(1, "Stop", ()), R(0, "Stop", ())],
         Z, (Q(1, 3), Q(1, 3), Q(1, 3)), (1, 9)),
    )


def check_example(name, rows, kappa, nu, counts):
    matrix = dense_from_raw(rows)
    system = identity_minus(matrix)
    adjoint = dense_solve(transpose(system), nu)
    ensure(dense_action(transpose(system), adjoint) == tuple(nu), "dense adjoint equation")
    C = Q(max(row.fuel for row in rows)) + O / (O - kappa)
    graph = ref.prepare(rows, kappa)
    ensure(dense_from_raw(graph.rows) == matrix, name + ": coalescing")
    ensure(graph.raw_edge_count == sum(len(row.edges) for row in rows), "raw count")
    ensure(len(graph.layers) == len({row.fuel for row in rows}), "nonempty index")
    ensure(sum(adjoint, Z) <= C, "complete propagation")
    # Shared two-parameter derivative includes signed contributions at all nodes.
    b = tuple((Q((i + 1) * (1 if i % 2 == 0 else -1), 5), Q(2 * i - 3, 7))
              for i in range(len(rows)))
    direction = (Q(2, 3), Q(-1, 5))
    rhs = tuple(sum((a * d for a, d in zip(row, direction)), Z) for row in b)
    primal = dense_solve(system, rhs)
    ensure(dense_action(system, primal) == rhs, "dense primal equation")
    exact_gradient = tuple(sum((adjoint[i] * b[i][j] for i in range(len(rows))), Z)
                           for j in range(2))
    dJ_primal = sum((u * v for u, v in zip(nu, primal)), Z)
    dJ_adjoint = sum((a * d for a, d in zip(exact_gradient, direction)), Z)
    ensure(dJ_primal == dJ_adjoint, "independent primal/adjoint equality")
    B_b = max(sum((abs(x) for x in row), Z) for row in b)
    runs = []
    positive_flow = any(row.kind == "Flow" and any(Q(w) > Z for _, w in row.edges)
                        for row in rows)
    for n in counts:
        result = ref.solve(graph, nu, n)
        expected, expected_inflows = dense_layer_iteration(matrix, rows, nu, n)
        ensure(result.lambda_hat == expected, "independent finite Neumann equality")
        dense_at = dense_action(transpose(matrix), result.lambda_hat)
        residual = tuple(u + a - x for u, a, x in zip(nu, dense_at, result.lambda_hat))
        norm = sum((abs(x) for x in residual), Z)
        error = sum((abs(a - x) for a, x in zip(adjoint, result.lambda_hat)), Z)
        tail = kappa ** n if positive_flow else Z
        ensure(result.residual == residual and all(x >= Z for x in residual),
               "actual full residual and nonnegativity")
        ensure(all(Z <= x <= a for x, a in zip(result.lambda_hat, adjoint)),
               "componentwise monotone lower approximation")
        ensure(norm <= tail and error <= C * norm and error <= C * tail,
               "strong tail and posterior error")
        ensure(result.C_K == C and result.strong_residual_bound == tail
               and result.posterior_state_error_bound == C * norm
               and result.uniform_state_error_bound == C * tail, "reported bounds")
        for trace in result.layers:
            ensure(trace.inflow == expected_inflows[trace.fuel],
                   "unrenormalized inherited inflow")
            ensure(trace.residual == tuple(residual[i] for i in trace.nodes),
                   "layer/full residual join")
        ensure(result.steps.flow_multiply_adds == (n - 1) * graph.flow_edge_count,
               "sparse Flow work count")
        ensure(result.steps.reset_unit_adds == graph.reset_edge_count
               and result.steps.final_node_adds == len(rows)
               and result.steps.residual_edge_multiply_adds ==
               graph.flow_edge_count + graph.reset_edge_count, "linear pass counts")
        if not positive_flow:
            ensure(result.steps.increment_rounds == 0
                   and result.steps.target_copy_slots == 0
                   and result.tail_kind == "ZERO_FLOW_EXACT", "zero Flow skips n")
        if name == "sharp_flow_tail":
            ensure(norm == tail and error == C * tail, "sharp one-row tail")
        calls = []
        def callback(weights):
            ensure(weights is result.lambda_hat and type(weights) is tuple,
                   "frozen full VJP argument")
            calls.append(weights)
            return tuple(sum((weights[i] * b[i][j] for i in range(len(rows))), Z)
                         for j in range(2))
        approximate_gradient = ref.contract_vjp(result, callback, 2)
        ensure(len(calls) == 1, "one callback invocation")
        gradient_error = sum((abs(x - y) for x, y in
                              zip(exact_gradient, approximate_gradient)), Z)
        posterior_g, uniform_g = ref.gradient_error_bounds(result, B_b)
        ensure(gradient_error <= posterior_g and gradient_error <= uniform_g,
               "complete external b gradient bound")
        runs.append({"n": n, "sparse_result": result,
                     "independent_dense_approximation": expected,
                     "actual_state_error_l1": error,
                     "approximate_gradient": approximate_gradient,
                     "actual_gradient_error_l1": gradient_error,
                     "gradient_bounds": (posterior_g, uniform_g), "VJP_calls": len(calls)})
    signed = tuple(Q((i + 1) * (-1 if i % 2 == 0 else 1), 7) for i in range(len(rows)))
    r, rnorm, bound = ref.arbitrary_candidate_error_bound(graph, nu, signed)
    dense_signed_action = dense_action(transpose(matrix), signed)
    expected_r = tuple(u + a - x for u, a, x in zip(nu, dense_signed_action, signed))
    signed_error = sum((abs(a - x) for a, x in zip(adjoint, signed)), Z)
    ensure(r == expected_r and rnorm == sum((abs(x) for x in r), Z)
           and signed_error <= bound == C * rnorm, "arbitrary signed residual bound")
    if name == "sharp_reset_propagation":
        ensure(sum(adjoint, Z) == C, "sharp reset plus Flow propagation constant")
        zero_r, zero_norm, zero_bound = ref.arbitrary_candidate_error_bound(
            graph, nu, (Z,) * len(rows))
        ensure(zero_r == nu and zero_norm == O and zero_bound == sum(adjoint, Z),
               "sharp zero-candidate posterior bound")
    return {"name": name, "input": {"rows": rows, "kappa": kappa, "nu": nu, "n": counts},
            "dense_A": matrix, "dense_exact_adjoint": adjoint, "complete_b": b,
            "direction": direction, "dense_primal_direction": primal,
            "exact_gradient": exact_gradient, "primal_DJ": dJ_primal,
            "adjoint_DJ": dJ_adjoint, "B_b_l1": B_b, "runs": runs,
            "signed_candidate": signed, "signed_residual": r,
            "signed_error": signed_error, "signed_bound": bound}


def invalid_cases():
    R = ref.Row
    tests = []
    def graph_case(name, rows, kappa, message):
        tests.append((name, {"operation": "prepare", "rows": rows, "kappa": kappa},
                      message, lambda: ref.prepare(rows, kappa)))
    graph_case("empty_graph", [], 0, "node count")
    for fuel in (True, -1, ref.MAX_COUNT + 1):
        graph_case("bad_fuel_" + str(fuel), [R(fuel, "Stop", ())], 0, "fuel")
    graph_case("unknown_kind", [R(0, "Jump", ())], 0, "row kind")
    for kap in (True, 0.5, 1, Q(-1, 4)):
        graph_case("bad_kappa_" + str(kap), [R(0, "Stop", ())], kap, "kappa")
    for weight in (True, 0.5, Q(-1, 4)):
        graph_case("bad_weight_" + str(weight), [R(0, "Flow", ((0, weight),))],
                   Q(3, 4), "weight")
    for child in (True, -1, 1):
        graph_case("bad_child_" + str(child), [R(0, "Flow", ((child, Q(1, 2)),))],
                   Q(3, 4), "child")
    graph_case("flow_crosses_fuel", [R(1, "Flow", ((1, Q(1, 2)),)), R(0, "Stop", ())],
               Q(1, 2), "leaves fuel layer")
    graph_case("flow_overweight", [R(0, "Flow", ((0, Q(3, 4)),))],
               Q(1, 2), "row sum")
    graph_case("reset_empty", [R(1, "Reset", ())], 0, "one unit edge")
    graph_case("reset_nonunit", [R(1, "Reset", ((1, Q(1, 2)),)), R(0, "Stop", ())],
               0, "one unit edge")
    graph_case("reset_multiple", [R(2, "Reset", ((1, Q(1, 2)), (2, Q(1, 2)))),
                                 R(0, "Stop", ()), R(1, "Stop", ())], 0, "one unit edge")
    graph_case("reset_not_lower", [R(0, "Reset", ((1, 1),)), R(0, "Stop", ())],
               0, "strictly decrease")
    graph_case("stop_zero_edge", [R(0, "Stop", ((0, 0),))], 0, "explicit edge")
    graph_case("edge_wrong_shape", [R(0, "Flow", ((0, 1, 2),))], 0, "expected child")

    base_rows = [R(0, "Stop", ()), R(0, "Stop", ())]
    graph = ref.prepare(base_rows, 0)
    seed = (Q(1, 2), Q(1, 2))
    result = ref.solve(graph, seed, 1)
    for name, bad in (("negative", (-1, 2)), ("not_one", (1, 1)),
                      ("float", (0.5, 0.5)), ("bool", (True, False)),
                      ("dimension", (1,))):
        tests.append(("bad_nu_" + name, {"operation": "solve", "rows": base_rows,
                      "kappa": 0, "nu": bad, "n": 1}, "nu",
                      lambda bad=bad: ref.solve(graph, bad, 1)))
    for n in (0, -1, True, 1.0, ref.MAX_COUNT + 1):
        tests.append(("bad_n_" + str(n), {"operation": "solve", "rows": base_rows,
                      "kappa": 0, "nu": seed, "n": n}, "n:",
                      lambda n=n: ref.solve(graph, seed, n)))
    for p in (True, -1, 1.0, ref.MAX_COUNT + 1):
        tests.append(("bad_parameter_count_" + str(p),
                      {"operation": "contract_vjp", "parameter_count": p,
                       "callback_return": ()}, "parameter_count",
                      lambda p=p: ref.contract_vjp(result, lambda _: (), p)))
    for name, output in (("dimension", ()), ("float", (0.5,)), ("bool", (True,))):
        tests.append(("bad_vjp_" + name, {"operation": "contract_vjp",
                      "parameter_count": 1, "callback_return": output}, "VJP output",
                      lambda output=output: ref.contract_vjp(result, lambda _: output, 1)))
    for bound in (Q(-1), 0.5):
        tests.append(("bad_B_b_" + str(bound), {"operation": "gradient_error_bounds",
                      "B_b": bound}, "B_b", lambda bound=bound:
                      ref.gradient_error_bounds(result, bound)))
    for candidate in ((1,), (0.5, 0.5)):
        tests.append(("bad_candidate_" + str(candidate),
                      {"operation": "arbitrary_candidate_error_bound",
                       "rows": base_rows, "kappa": 0, "nu": seed, "candidate": candidate},
                      "candidate", lambda candidate=candidate:
                      ref.arbitrary_candidate_error_bound(graph, seed, candidate)))
    records = []
    for name, request, expected, call in tests:
        try:
            call()
        except ValueError as error:
            ensure(expected in str(error), name + ": wrong rejection reason")
            records.append({"name": name, "request": request,
                            "expected_message_fragment": expected,
                            "exception": "ValueError", "actual_reason": str(error)})
        else:
            raise AssertionError(name + ": invalid request accepted")
    return records


def mutation_and_callback_checks():
    mutable_edge = [0, Q(1, 2)]
    mutable_rows = [ref.Row(0, "Flow", [mutable_edge])]
    graph = ref.prepare(mutable_rows, Q(1, 2))
    mutable_edge[1] = Z
    mutable_rows[:] = [ref.Row(9, "Stop", ())]
    ensure(graph.rows == (ref.Row(0, "Flow", ((0, Q(1, 2)),)),), "deep copy")
    try:
        graph.rows[0].fuel = 2
    except FrozenInstanceError:
        pass
    else:
        raise AssertionError("normalized row is not frozen")
    result = ref.solve(graph, (O,), 1)
    calls = []
    def failing_callback(weights):
        calls.append(weights)
        raise RuntimeError("registered callback failure")
    try:
        ref.contract_vjp(result, failing_callback, 1)
    except RuntimeError as error:
        ensure(str(error) == "registered callback failure", "exception propagation")
    else:
        raise AssertionError("callback failure swallowed")
    ensure(len(calls) == 1, "failed callback was replayed")
    return {"original_graph_after_mutation": graph.rows,
            "mutable_raw_after_mutation": mutable_rows,
            "frozen_assignment_rejected": True,
            "failing_callback_calls": len(calls),
            "failing_callback_reason": "registered callback failure"}


def main():
    global CHECK_COUNT
    CHECK_COUNT = 0
    positive = [check_example(*case) for case in examples()]
    negative = invalid_cases()
    behavior = mutation_and_callback_checks()
    result = {"status": "SELF_CHECK_PASSED_AFTER_EXECUTION",
              "positive_cases": positive, "negative_cases": negative,
              "immutability_and_callback": behavior,
              "assertions_passed": CHECK_COUNT,
              "positive_case_count": len(positive),
              "positive_solve_count": sum(len(x["runs"]) for x in positive),
              "negative_case_count": len(negative),
              "maximum_actual_residual_l1": max(
                  run["sparse_result"].residual_l1 for case in positive for run in case["runs"]),
              "scope": "exact small graphs; no model/native/float/performance qualification"}
    raw = json.dumps(wire(result), ensure_ascii=False, sort_keys=True,
                     separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
    if len(raw) > 2 * 1024 * 1024:
        raise RuntimeError("complete self-check output exceeds declared 2 MiB cap")
    import sys
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
