"""Full structural admission, followed by explicitly metered row preparation."""
from fractions import Fraction
from joint_bounded_score_v1 import leaf
from joint_bounded_dag_v1 import admission as original
from joint_bounded_dag_v1.contract import need
from .contract import VERSION, Scope, RowBinding, Problem, ScoreLeaf, Chance, TVChance


def _label(value):
    return type(value) is str and 0 < len(value) <= 64 and value.isascii()


def _binding(value, role, t):
    t.step("wide_scope_type", lambda: need(type(value) is Scope, "WIDE_SCOPE_TYPE"))
    t.step("wide_scope_version", lambda: need(
        type(value.version) is str and value.version == VERSION, "WIDE_SCOPE_VERSION"))
    original._scope(value.dag_scope, role, t)
    t.step("wide_model_axis", lambda: need(_label(value.joint_model_id)
        and _label(value.joint_axis_id), "WIDE_MODEL_AXIS"), 2)
    t.step("wide_row_shape", lambda: need(type(value.rows) is tuple
        and len(value.rows) <= 256, "ROW_BINDING_SHAPE"))
    previous, names = -1, set()
    for binding in value.rows:
        def member():
            need(type(binding) is RowBinding, "ROW_BINDING_TYPE")
            need(type(binding.node_index) is int
                and previous < binding.node_index <= 256, "ROW_BINDING_INDEX")
            need(_label(binding.row_id) and binding.row_id not in names,
                 "ROW_BINDING_ID")
            names.add(binding.row_id)
            return binding.node_index
        previous = t.step("wide_row_binding", member, 4)
    return {binding.node_index: binding.row_id for binding in value.rows}


def admit(problem, expected_scope, t):
    t.step("problem", lambda: need(type(problem) is Problem, "WIDE_PROBLEM_TYPE"))
    expected_rows = _binding(expected_scope, "expected", t)
    _binding(problem.binding, "declared", t)
    t.step("wide_scope_binding", lambda: need(
        problem.binding == expected_scope, "WIDE_SCOPE_MISMATCH"))
    k, d = len(problem.scope.model_ids), len(problem.scope.modality_ids)
    settings = leaf.Progress(source=problem)
    t.p.admissions.append(("settings", settings))
    original._settings(problem, k, d, leaf._Run(t.work, settings))
    t.step("graph_shape", lambda: need(type(problem.nodes) is tuple
        and 1 <= len(problem.nodes) <= 257 and type(problem.fees) is tuple
        and len(problem.fees) == len(problem.nodes), "GRAPH_SHAPE"))
    reports, scenarios, edges, leaves = {}, set(), 0, 0
    wide_indices, wide_edges = [], 0
    for index, (node, fee) in enumerate(zip(problem.nodes, problem.fees)):
        t.step("fee", lambda: original._fraction32(fee))
        t.step("fee_cap", lambda: need(fee <= Fraction(1, 32), "FEE_CAP"))
        t.step("node_type", lambda: need(
            type(node) in (ScoreLeaf, Chance, TVChance), "NODE_TYPE"))
        if type(node) is ScoreLeaf:
            t.step("leaf_fee", lambda: need(fee == 0, "LEAF_FEE"))
            original._leaf(node.source, problem, index, reports, scenarios, t)
            leaves += 1
            continue
        t.step("chance_shape", lambda: need(type(node.children) is tuple
            and 1 <= len(node.children) <= 256, "CHANCE_SHAPE"))
        edges += len(node.children)
        t.step("edge_cap", lambda: need(edges <= 512, "EDGE_CAP"))
        seen = set()
        for child in node.children:
            t.step("child", lambda: need(type(child) is int
                and 0 <= child < index and child not in seen, "CHILD_INDEX"))
            seen.add(child)
        if type(node) is TVChance:
            t.step("wide_node_binding", lambda: need(
                index in expected_rows, "MISSING_ROW_BINDING"))
            wide_indices.append(index)
            wide_edges += len(node.children)
        else:
            t.step("legacy_law_shape", lambda: need(type(node.probabilities) is tuple
                and len(node.probabilities) == len(node.children), "CHANCE_SHAPE"))
            total = Fraction(0)
            for probability in node.probabilities:
                t.step("law_fraction", lambda: original._fraction32(probability))
                total = t.step("law_sum", lambda: original._sum32(total, probability))
            t.step("law_normalized", lambda: need(total == 1, "LAW_SUM"))
    t.step("complete_row_binding", lambda: need(
        tuple(wide_indices) == tuple(expected_rows), "ROW_BINDING_CATALOG"),
        max(1, len(expected_rows)))
    reached, stack = set(), [len(problem.nodes) - 1]
    while stack:
        index = t.step("reachability", stack.pop)
        if index not in reached:
            reached.add(index)
            node = problem.nodes[index]
            if type(node) in (Chance, TVChance):
                t.step("reachability_edges", lambda: stack.extend(node.children),
                       len(node.children))
    t.step("all_reachable", lambda: need(len(reached) == len(problem.nodes), "UNREACHABLE"))
    chances, count, wide_count = len(problem.nodes) - leaves, len(problem.nodes), len(wide_indices)
    inherited = 63720 * leaves + 201128 * chances + 128 * edges + 64 * count + 20000
    tv_rows = 30 * wide_count + 24 * wide_edges
    wrapper = 64 * wide_count + 16 * edges + 16 * count + 4096
    t.p.planned.update(leaf_calls=leaves, backups=chances, phi_calls=2 * chances,
        moments=3 * chances, inverse_calls=chances, cosh_calls_at_most=2 * chances,
        nodes=count, edges=edges, tv_rows=wide_count, tv_edges=wide_edges,
        tv_row_rational_calls=wide_edges, tv_row_reservation_upper=tv_rows,
        wrapper_reservation_upper=wrapper, inherited_reservation_upper=inherited,
        reserved_units_upper_bound=inherited + tv_rows + wrapper)
    return k, expected_rows
