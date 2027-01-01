"""Construct every queried problem from one immutable base; no imported results."""
from dataclasses import replace
from joint_bounded_score_v1 import leaf
from joint_bounded_dag_v1.contract import Scope as DagScope, need
from tv104_joint_bounded_dag_v1 import Problem, Scope, ScoreLeaf, Chance, TVChance
from rectangular_tv_gap_v1.bridge import _printable
from rectangular_tv_two_pass_v1 import evaluate as evaluate_point
from rectangular_tv_two_pass_v1 import Progress as PointProgress, Result as PointResult
from .contract import Query
from .meter import Meter

SCALE = 1 << 256


def weights(values, k, paid, epsilon, m):
    m.perform("weight_shape", lambda: need(type(values) is tuple
        and len(values) == k, "BUNDLE_WEIGHT_SHAPE"))
    parts, denominator = [], 1
    for index, value in enumerate(values):
        n, d = m.ratio(value, 128)
        need(0 <= n <= d, "BUNDLE_WEIGHT_DOMAIN")
        if paid & (1 << index):
            need(m.op("cmp", m.op("mul", n, epsilon[1]),
                 m.op("mul", epsilon[0], d)) >= 0, "BUNDLE_WEIGHT_FLOOR")
        else:
            need(n == 0, "BUNDLE_UNPAID_WEIGHT")
        denominator = m.op("mul", m.op("div", denominator,
                           m.op("gcd", denominator, d)), d)
        need(denominator.bit_length() <= 128, "BUNDLE_WEIGHT_COMMON_BITS")
        parts.append((n, d))
    total = 0
    for n, d in parts:
        total = m.op("add", total, m.op("mul", n, m.op("div", denominator, d)))
    need(total == denominator, "BUNDLE_WEIGHT_SUM")
    return denominator


def admit(base, expected, epsilon, queries, m):
    def header():
        need(type(base) is Problem and type(expected) is Scope
             and base.binding is expected and type(base.scope) is DagScope,
             "BUNDLE_BASE_SCOPE_OBJECT")
        need(type(base.nodes) is tuple and 1 <= len(base.nodes) <= 257
             and type(base.fees) is tuple and len(base.fees) == len(base.nodes),
             "BUNDLE_BASE_GRAPH_SHAPE")
        need(type(base.scope.model_ids) is tuple and 1 <= len(base.scope.model_ids) <= 4
             and type(base.scope.modality_ids) is tuple
             and 1 <= len(base.scope.modality_ids) <= 4, "BUNDLE_BASE_AXES")
        need(type(base.paid_mask) is int
             and 0 < base.paid_mask < 1 << len(base.scope.model_ids), "BUNDLE_PAID_MASK")
        need(type(queries) is tuple and 1 <= len(queries) <= 8, "BUNDLE_QUERY_COUNT")
    m.perform("base_header", header, 32)
    m.perform("base_point", lambda: need(_printable(base.scope.point_id),
                                         "BUNDLE_BASE_POINT"), 64)
    en, ed = m.ratio(epsilon, 512)
    count = base.paid_mask.bit_count()
    need(0 <= en and m.op("mul", en, count) <= ed, "BUNDLE_EPSILON")
    k = len(base.scope.model_ids)
    weights(base.weights, k, base.paid_mask, (0, 1), m)
    edges = 0
    for node in base.nodes:
        m.perform("node_type", lambda: need(type(node) in (ScoreLeaf, Chance, TVChance),
                                            "BUNDLE_BASE_NODE_TYPE"))
        if type(node) is ScoreLeaf:
            m.perform("leaf_template", lambda: need(type(node.source) is leaf.Input
                and type(node.source.scope) is leaf.Scope
                and node.source.scope.point_id == base.scope.point_id,
                "BUNDLE_BASE_LEAF_POINT"), 8)
            weights(node.source.weights, k, base.paid_mask, (0, 1), m)
            m.perform("leaf_weights", lambda: need(node.source.weights == base.weights,
                                                   "BUNDLE_BASE_LEAF_WEIGHTS"), k)
        else:
            m.perform("children", lambda: need(type(node.children) is tuple
                and 1 <= len(node.children) <= 256, "BUNDLE_CHILDREN"))
            edges += len(node.children)
            need(edges <= 512, "BUNDLE_EDGE_CAP")
    for query in queries:
        m.perform("query", lambda: need(type(query) is Query
            and _printable(query.point_id), "BUNDLE_QUERY"), 64)
        weights(query.weights, k, base.paid_mask, (en, ed), m)
    return edges


def collect(base, expected, epsilon, query, work, p):
    record = dict(query=query, source=None, scope=None, progress=PointProgress(),
                  result=None, local_returned=False, committed=False)
    p.point_records.append(record)
    m = Meter(work, p, "point")
    scope = m.perform("point_scope", lambda: replace(base.scope, point_id=query.point_id), 32)
    binding = m.perform("point_binding", lambda: replace(expected, dag_scope=scope), 8)
    nodes = []
    for node in base.nodes:
        def derive():
            if type(node) is not ScoreLeaf:
                return node
            source = node.source
            return ScoreLeaf(replace(source, weights=query.weights,
                scope=replace(source.scope, point_id=query.point_id)))
        nodes.append(m.perform("point_node", derive, 32))
    source = m.perform("point_problem", lambda: replace(base, binding=binding,
        weights=query.weights, nodes=tuple(nodes)), 16)
    record["source"], record["scope"] = source, binding

    def invoke():
        p.point_attempts += 1
        out = evaluate_point(source, expected_scope=binding, epsilon=epsilon,
                             work=work, progress=record["progress"])
        record["result"], record["local_returned"] = out, True
        p.point_returns += 1
        return out
    out = m.perform("point_public_call", invoke)
    m.perform("returned_links", lambda: need(type(out) is PointResult
        and out.original_source is source and out.expected_scope is binding
        and out.point.source is out.model and out.model.fees is base.fees
        and out.model.weights is query.weights and out.face.full_weights is query.weights
        and out.face.paid_mask == base.paid_mask and out.face.epsilon == epsilon,
        "BUNDLE_POINT_LINK"), 64)
    if p.points:
        m.perform("common_uncertainty", lambda: need(
            out.uncertainty_spec == p.points[0].uncertainty_spec
            and out.face.indices == p.points[0].face.indices,
            "BUNDLE_COMMON_UNCERTAINTY"),
            64 + 32 * len(base.nodes) + 8 * p.edge_count)
    lower, upper, best = out.lower_nodes[-1], out.gap.value_upper, p.scalar_upper
    if best is None or m.compare(upper, best) < 0:
        best = upper
    selected = m.perform("fallback_selection", lambda: len(p.points)
        if p.lower_units is None or lower > p.lower_units else p.selected_point, 8)
    record["candidate_fallback"] = (best, selected)
    m.finish()
    p.points.append(out)
    p.scalar_upper, p.selected_point = best, selected
    p.lower_units = p.points[selected].lower_nodes[-1]
    record["committed"] = True
