"""Exact sparse adjoint reference. Source-only delivery; no execution claimed.

The graph, policy, parameter point and forward value V are fixed externally.
Only Fraction and exact int scalars are admitted. No float mode, root solver,
model, automatic differentiation engine or hardware qualification is included.
"""
from dataclasses import dataclass
from fractions import Fraction
from typing import Callable

Q = Fraction
ZERO, ONE = Q(0), Q(1)
MAX_COUNT = 2_147_483_647


def integer(value, name, low=0, high=MAX_COUNT):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(name + ": exact integer outside admitted range")
    return value


def exact(value, name):
    if type(value) is int or type(value) is Q:
        return Q(value)
    raise ValueError(name + ": expected exact Fraction or int")


def vector(values, size, name):
    if type(values) not in (tuple, list) or len(values) != size:
        raise ValueError(name + ": wrong sequence or dimension")
    return tuple(exact(x, name) for x in values)


@dataclass(frozen=True)
class Row:
    fuel: int
    kind: str
    edges: tuple


@dataclass(frozen=True)
class Layer:
    fuel: int
    nodes: tuple
    flow: tuple
    targets: tuple
    resets: tuple


@dataclass(frozen=True, init=False)
class Graph:
    rows: tuple
    kappa: Q
    layers: tuple
    K: int
    raw_edge_count: int
    flow_edge_count: int
    reset_edge_count: int

    def __init__(self, rows, kappa):
        if type(rows) not in (tuple, list):
            raise ValueError("rows: expected list or tuple")
        integer(len(rows), "node count", 1)
        kap = exact(kappa, "kappa")
        if not ZERO <= kap < ONE:
            raise ValueError("kappa: require 0 <= kappa < 1")
        original = tuple(rows)
        for row in original:
            if type(row) is not Row:
                raise ValueError("row: expected Row")
            integer(row.fuel, "fuel")
            if type(row.kind) is not str or row.kind not in ("Flow", "Reset", "Stop"):
                raise ValueError("row kind")
            if type(row.edges) not in (tuple, list):
                raise ValueError("edges: expected list or tuple")

        normalized, raw_count = [], 0
        for row in original:
            raw_count += len(row.edges)
            integer(raw_count, "raw edge count")
            if row.kind == "Stop" and row.edges:
                raise ValueError("Stop: every explicit edge is forbidden")
            merged = {}
            for edge in tuple(row.edges):
                if type(edge) not in (tuple, list) or len(edge) != 2:
                    raise ValueError("edge: expected child and weight")
                child = integer(edge[0], "child", 0, len(original) - 1)
                weight = exact(edge[1], "weight")
                if weight < ZERO:
                    raise ValueError("edge: negative weight")
                merged[child] = merged.get(child, ZERO) + weight
            edges = tuple((j, w) for j, w in merged.items() if w != ZERO)
            if row.kind == "Flow":
                if any(original[j].fuel != row.fuel for j, _ in edges):
                    raise ValueError("Flow: nonzero edge leaves fuel layer")
                if sum((w for _, w in edges), ZERO) > kap:
                    raise ValueError("Flow: row sum exceeds kappa")
            elif row.kind == "Reset":
                if len(edges) != 1 or edges[0][1] != ONE:
                    raise ValueError("Reset: normalized row must be one unit edge")
                if original[edges[0][0]].fuel >= row.fuel:
                    raise ValueError("Reset: fuel must strictly decrease")
            normalized.append(Row(row.fuel, row.kind, edges))
        frozen = tuple(normalized)
        groups = {}
        for i, row in enumerate(frozen):
            groups.setdefault(row.fuel, []).append(i)
        layers, flow_count, reset_count = [], 0, 0
        for fuel in sorted(groups, reverse=True):
            nodes = tuple(groups[fuel])
            flow, resets, targets = [], [], {}
            for i in nodes:
                row = frozen[i]
                if row.kind == "Flow":
                    for j, w in row.edges:
                        flow.append((i, j, w))
                        targets.setdefault(j, None)
                elif row.kind == "Reset":
                    resets.append((i, row.edges[0][0]))
            flow_count += len(flow)
            reset_count += len(resets)
            layers.append(Layer(fuel, nodes, tuple(flow), tuple(targets), tuple(resets)))
        for name, value in (
            ("rows", frozen), ("kappa", kap), ("layers", tuple(layers)),
            ("K", max(groups)), ("raw_edge_count", raw_count),
            ("flow_edge_count", flow_count), ("reset_edge_count", reset_count),
        ):
            object.__setattr__(self, name, value)


def prepare(rows, kappa):
    """Copy every raw row/edge into immutable normalized records.

    Duplicate edges are summed first. Reset must then have one unit child;
    zero coefficients are discarded. Stop rejects even an explicit zero edge.
    Normalized edge order follows first child occurrence in the raw sequence.
    """
    return Graph(rows, kappa)


def require_graph(graph):
    if type(graph) is not Graph:
        raise ValueError("graph: expected prepared Graph")


def probability_seed(graph, nu):
    require_graph(graph)
    seed = vector(nu, len(graph.rows), "nu")
    if any(x < ZERO for x in seed) or sum(seed, ZERO) != ONE:
        raise ValueError("nu: require nonnegative total mass exactly one")
    return seed


def propagation_constant(graph):
    require_graph(graph)
    return Q(graph.K) + ONE / (ONE - graph.kappa)


def _action(graph, values):
    output, visits = [ZERO] * len(graph.rows), 0
    for i, row in enumerate(graph.rows):
        for child, weight in row.edges:
            output[child] += weight * values[i]
            visits += 1
    return tuple(output), visits


def transpose_action(graph, values):
    require_graph(graph)
    return _action(graph, vector(values, len(graph.rows), "values"))[0]


def _residual(graph, seed, candidate):
    action, visits = _action(graph, candidate)
    return tuple(u + a - x for u, a, x in zip(seed, action, candidate)), visits


def true_residual(graph, nu, candidate):
    seed = probability_seed(graph, nu)
    return _residual(graph, seed, vector(candidate, len(seed), "candidate"))[0]


@dataclass(frozen=True)
class LayerTrace:
    fuel: int
    nodes: tuple
    inflow: tuple
    residual: tuple
    increment_rounds: int
    flow_target_count: int


@dataclass(frozen=True)
class Steps:
    """Executed loop counters; not total CPU, bit operations or Fraction gcd cost."""
    flow_multiply_adds: int
    reset_unit_adds: int
    final_node_adds: int
    target_zero_slots: int
    target_copy_slots: int
    residual_edge_multiply_adds: int
    residual_coordinate_add_sub_pairs: int
    nonempty_layers: int
    zero_flow_layers: int
    increment_rounds: int


@dataclass(frozen=True)
class Result:
    n: int
    lambda_hat: tuple
    residual: tuple
    layers: tuple
    C_K: Q
    residual_l1: Q
    strong_residual_bound: Q
    posterior_state_error_bound: Q
    uniform_state_error_bound: Q
    tail_kind: str
    steps: Steps


def solve(graph, nu, n):
    """Uniform n terms on every nonempty layer; exact sparse increment algorithm."""
    integer(n, "n", 1)
    seed = probability_seed(graph, nu)
    incoming, answer = list(seed), [ZERO] * len(seed)
    records = []
    flow_ops = reset_ops = node_ops = zero_slots = copy_slots = rounds = no_flow = 0
    for layer in graph.layers:
        inflow = tuple(incoming[i] for i in layer.nodes)
        delta = {}
        local_rounds = 0
        if layer.flow and n > 1:
            t = {j: ZERO for j in layer.targets}
            zero_slots += len(t)
            for i, j, w in layer.flow:
                t[j] += w * incoming[i]
                flow_ops += 1
            delta = t.copy()  # delta^(2) = B u; B delta^(1) is identically zero.
            copy_slots += len(t)
            local_rounds = 1
            for _ in range(2, n):
                following = t.copy()
                copy_slots += len(t)
                for i, j, w in layer.flow:
                    following[j] += w * delta.get(i, ZERO)
                    flow_ops += 1
                delta = following
                local_rounds += 1
        if not layer.flow:
            no_flow += 1
        for i in layer.nodes:
            answer[i] = incoming[i] + delta.get(i, ZERO)
            node_ops += 1
        records.append((layer, inflow, local_rounds))
        rounds += local_rounds
        for i, child in layer.resets:
            incoming[child] += answer[i]
            reset_ops += 1

    frozen_answer = tuple(answer)
    residual, residual_ops = _residual(graph, seed, frozen_answer)
    norm = sum((abs(x) for x in residual), ZERO)
    C = propagation_constant(graph)
    # Avoid even a large exact exponent when the entire graph has zero Flow.
    tail = graph.kappa ** n if graph.flow_edge_count else ZERO
    kind = "COMMON_N_KAPPA_POWER" if graph.flow_edge_count else "ZERO_FLOW_EXACT"
    if any(x < ZERO for x in residual) or norm > tail:
        raise ArithmeticError("exact nonnegative common-n tail invariant failed")
    traces = tuple(
        LayerTrace(layer.fuel, layer.nodes, inflow,
                   tuple(residual[i] for i in layer.nodes), count, len(layer.targets))
        for layer, inflow, count in records
    )
    return Result(
        n, frozen_answer, residual, traces, C, norm, tail, C * norm, C * tail, kind,
        Steps(flow_ops, reset_ops, node_ops, zero_slots, copy_slots,
              residual_ops, len(seed), len(graph.layers), no_flow, rounds),
    )


def arbitrary_candidate_error_bound(graph, nu, candidate):
    """Any signed candidate: full residual, its l1 norm, and C_K times that norm."""
    residual = true_residual(graph, nu, candidate)
    norm = sum((abs(x) for x in residual), ZERO)
    return residual, norm, propagation_constant(graph) * norm


def gradient_error_bounds(result, B_b):
    """Conditional on an EXTERNALLY proved complete local derivative norm B_b."""
    if type(result) is not Result:
        raise ValueError("result: expected Result")
    bound = exact(B_b, "B_b")
    if bound < ZERO:
        raise ValueError("B_b: negative")
    return (bound * result.posterior_state_error_bound,
            bound * result.uniform_state_error_bound)


def contract_vjp(result, callback: Callable, parameter_count):
    """Call callback exactly once with frozen lambda_hat, without retries.

    The callback is responsible for the SAME V/theta and the COMPLETE
    b = D_theta T at fixed V, including every shared-parameter path.
    Output dimension/exact-scalar checks do not validate completeness of b,
    any claimed B_b, forward-value accuracy, or the callback's side effects.
    Callback exceptions propagate. No N-by-parameter matrix is built here.
    """
    if type(result) is not Result or not callable(callback):
        raise ValueError("result/callback")
    integer(parameter_count, "parameter_count")
    returned = callback(result.lambda_hat)
    return vector(returned, parameter_count, "VJP output")
