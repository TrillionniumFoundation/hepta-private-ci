"""Whole-graph admission before any score or NDU backup is evaluated."""
from fractions import Fraction
from math import gcd
from joint_bounded_score_v1 import leaf
from .contract import VERSION, COMMON_FIELDS, Scope, Problem, ScoreLeaf, Chance, need


def _scope(value, role, t):
    t.step("scope_type", lambda: need(type(value) is Scope, "SCOPE_TYPE"))
    t.step("scope_version", lambda: need(type(value.version) is str and value.version == VERSION
        and type(value.coordinates) is str
        and value.coordinates == "AMBIENT_BUNDLE_WEIGHTS", "SCOPE_VERSION"))
    t.step("scope_modalities", lambda: need(type(value.modality_ids) is tuple
        and 1 <= len(value.modality_ids) <= 4, "MODALITY_AXIS"))
    # Reuse the pinned leaf's strict scope admission, not its score evaluator.
    template = leaf.Scope(value.score_version, value.task_id, value.law_id,
        value.objective_id, value.fee_catalog_id, value.point_id, "DAG_SCOPE",
        value.report_version, value.epoch, value.model_ids, value.modality_ids,
        ("DAG_SCOPE",) * len(value.modality_ids), value.label_axes)
    p = leaf.Progress(source=value)
    t.p.admissions.append((role, p))
    leaf._Run(t.work, p).scope(template, role)


def _settings(value, k, d, r):
    r.step("settings_shape", (), lambda: need(type(value.weights) is tuple
        and len(value.weights) == k and type(value.eta) is tuple
        and len(value.eta) == d and type(value.paid_mask) is int
        and 0 < value.paid_mask < 1 << k, "SETTINGS_SHAPE"))
    total = Fraction(0)
    for i, weight in enumerate(value.weights):
        r.fraction(weight, ("weight", i))
        r.step("paid", (i,), lambda: need(
            bool(value.paid_mask & (1 << i)) or weight == 0, "UNPAID_WEIGHT"))
        total = r.op("add", total, weight, ("weights", i))
    r.step("weights", (), lambda: need(total == 1, "WEIGHT_SUM"))
    utility = r.fraction(value.gamma, ("gamma",))
    for m, eta in enumerate(value.eta):
        r.fraction(eta, ("eta", m))
        utility = r.op("add", utility, eta, ("utility", m))
    r.step("utility", (), lambda: need(utility <= 1, "UTILITY_TOTAL"))


def _leaf(value, problem, index, reports, scenarios, t):
    t.step("leaf_input", lambda: need(type(value) is leaf.Input, "LEAF_INPUT_TYPE"))
    p = leaf.Progress(source=value)
    t.p.admissions.append((index, p))
    r = leaf._Run(t.work, p)
    r.scope(value.scope, "leaf")
    r.step("common_scope", (), lambda: need(all(getattr(value.scope, name)
        == getattr(problem.scope, name) for name in COMMON_FIELDS), "COMMON_SCOPE"))
    k, d = len(problem.scope.model_ids), len(problem.scope.modality_ids)
    _settings(value, k, d, r)
    r.step("same_point", (), lambda: need(
        (value.weights, value.gamma, value.eta, value.paid_mask)
        == (problem.weights, problem.gamma, problem.eta, problem.paid_mask),
        "POINT_OR_UTILITY_MISMATCH"))
    r.step("scenario", (), lambda: need(
        value.scope.scenario_id not in scenarios, "DUPLICATE_SCENARIO"))
    scenarios.add(value.scope.scenario_id)
    r.step("tables", (), lambda: need(type(value.predictions) is tuple
        and len(value.predictions) == d and type(value.outcomes) is tuple
        and len(value.outcomes) == d, "PAIRED_TABLES"))
    for m, (table, labels, outcome) in enumerate(zip(
            value.predictions, value.scope.label_axes, value.outcomes)):
        r.step("table", (m,), lambda: need(type(table) is tuple and len(table) == k
            and type(outcome) is int and 0 <= outcome < len(labels), "PAIRED_TABLE"))
        for i, row in enumerate(table):
            r.step("row", (m, i), lambda: need(
                type(row) is tuple and len(row) == len(labels), "COMPLETE_ROW"))
            total = Fraction(0)
            for j, probability in enumerate(row):
                r.fraction(probability, ("probability", m, i, j))
                total = r.op("add", total, probability, ("row_sum", m, i, j))
            r.step("normalized", (m, i), lambda: need(total == 1, "ROW_SUM"))
        key = (m, value.scope.context_ids[m])
        def bind():
            if key in reports:
                need(reports[key] == table, "CONTEXT_REPORT_MISMATCH")
            else:
                need(sum(x[0] == m for x in reports) < 4, "CONTEXT_CAP")
                reports[key] = table
        t.step("context_report", bind, 1 + k * len(labels))


def _fraction32(value):
    need(type(value) is Fraction, "FRACTION32_TYPE")
    n, d = value.numerator, value.denominator
    need(type(n) is int and type(d) is int and d > 0, "FRACTION32_INTEGER")
    need(max(n.bit_length(), d.bit_length()) <= 32, "FRACTION32_BITS")
    need(0 <= n <= d and gcd(n, d) == 1, "UNIT_FRACTION32")
    return value


def _sum32(total, value):
    a, b = total.numerator.bit_length(), total.denominator.bit_length()
    c, d = value.numerator.bit_length(), value.denominator.bit_length()
    need(max(a + d, c + b) + 1 <= 8201 and b + d <= 8192, "ROW_SUM_BITS")
    return total + value


def admit(problem, expected_scope, t):
    t.step("problem", lambda: need(type(problem) is Problem, "PROBLEM_TYPE"))
    _scope(expected_scope, "expected", t)
    _scope(problem.scope, "declared", t)
    t.step("scope_binding", lambda: need(problem.scope == expected_scope, "SCOPE_MISMATCH"))
    k, d = len(problem.scope.model_ids), len(problem.scope.modality_ids)
    settings = leaf.Progress(source=problem)
    t.p.admissions.append(("settings", settings))
    _settings(problem, k, d, leaf._Run(t.work, settings))
    t.step("graph_shape", lambda: need(type(problem.nodes) is tuple
        and 1 <= len(problem.nodes) <= 257 and type(problem.fees) is tuple
        and len(problem.fees) == len(problem.nodes), "GRAPH_SHAPE"))
    reports, scenarios, edges, leaves = {}, set(), 0, 0
    for index, (node, fee) in enumerate(zip(problem.nodes, problem.fees)):
        t.step("fee", lambda: _fraction32(fee))
        t.step("fee_cap", lambda: need(fee <= Fraction(1, 32), "FEE_CAP"))
        t.step("node_type", lambda: need(type(node) in (ScoreLeaf, Chance), "NODE_TYPE"))
        if type(node) is ScoreLeaf:
            t.step("leaf_fee", lambda: need(fee == 0, "LEAF_FEE"))
            _leaf(node.source, problem, index, reports, scenarios, t)
            leaves += 1
            continue
        t.step("chance_shape", lambda: need(type(node.children) is tuple
            and 1 <= len(node.children) <= 256 and type(node.probabilities) is tuple
            and len(node.probabilities) == len(node.children), "CHANCE_SHAPE"))
        edges += len(node.children)
        t.step("edge_cap", lambda: need(edges <= 512, "EDGE_CAP"))
        total, seen = Fraction(0), set()
        for child, probability in zip(node.children, node.probabilities):
            t.step("child", lambda: need(type(child) is int
                and 0 <= child < index and child not in seen, "CHILD_INDEX"))
            seen.add(child)
            t.step("law_fraction", lambda: _fraction32(probability))
            total = t.step("law_sum", lambda: _sum32(total, probability))
        t.step("law_normalized", lambda: need(total == 1, "LAW_SUM"))
    reached, stack = set(), [len(problem.nodes) - 1]
    while stack:
        index = t.step("reachability", stack.pop)
        if index not in reached:
            reached.add(index)
            node = problem.nodes[index]
            if type(node) is Chance:
                t.step("reachability_edges", lambda: stack.extend(node.children),
                       len(node.children))
    t.step("all_reachable", lambda: need(len(reached) == len(problem.nodes), "UNREACHABLE"))
    chances, count = len(problem.nodes) - leaves, len(problem.nodes)
    t.p.planned.update(leaf_calls=leaves, backups=chances, phi_calls=2 * chances,
        moments=3 * chances, inverse_calls=chances, cosh_calls_at_most=2 * chances,
        nodes=count, edges=edges, reserved_units_upper_bound=
        63720 * leaves + 201128 * chances + 128 * edges + 64 * count + 20000)
    return k
