"""Small scalar binary64 reverse-mode engine; no analytic objective gradient.
Operations record local Jacobian edges. backward traverses the actual DAG.
Import alone constructs no graph, tensor, random state or data.
"""
from collections import namedtuple
import math
from .rational import LimitStop, need

Node = namedtuple("Node", ("graph", "index", "value", "parents"))

def finite(value):
    need(type(value) is float, "BINARY64_FLOAT_OPERAND")
    if not math.isfinite(value):
        raise LimitStop("NONFINITE_BINARY64_GRAPH_VALUE")
    return value

class Graph:
    def __init__(self, arithmetic, kind):
        need(kind in ("BP_GRAPH", "FIXTURE_GRAPH"), "PREDECLARED_GRAPH_KIND")
        self.a, self.kind = arithmetic, kind
        self.nodes, self.adjoints = [], None
        self.operator_count = self.edge_count = self.leaf_count = 0
        self.backward_done = False
        self.limit = 11000 if kind == "BP_GRAPH" else 64
        self.mark("graphs_started", cap=128 if kind == "BP_GRAPH" else 9)

    def mark(self, name, amount=1, cap=None):
        self.a.due()
        self.a.mark(self.kind+"_"+name, amount, cap)

    def operand(self, value):
        if type(value) is Node:
            need(value.graph is self and 0 <= value.index < len(self.nodes)
                 and self.nodes[value.index] is value, "SAME_GRAPH_NODE_IDENTITY")
            return value.value, value.index
        return finite(value), None

    def record(self, value, parents, leaf=False):
        finite(value)
        need(not self.backward_done and len(self.nodes) < self.limit, "FRESH_BOUNDED_GRAPH")
        need(type(parents) is tuple and len(parents) <= 2, "LOCAL_JACOBIAN_EDGE_COUNT")
        for index, coefficient in parents:
            need(type(index) is int and 0 <= index < len(self.nodes), "ACYCLIC_PARENT")
            finite(coefficient)
        node = Node(self, len(self.nodes), value, parents)
        self.nodes.append(node)
        if leaf:
            self.leaf_count += 1
            self.mark("leaves_recorded")
        else:
            self.operator_count += 1
            self.edge_count += len(parents)
            self.mark("forward_operators_returned")
            self.mark("local_Jacobian_edges_recorded", len(parents))
        self.mark("nodes_recorded")
        return node

    def leaf(self, value):
        need(self.leaf_count < 12 and len(self.nodes) == self.leaf_count,
             "AT_MOST12_LEAVES_BEFORE_OPERATORS")
        return self.record(finite(value), (), leaf=True)

    def operation(self, kind, left, right):
        x, ix = self.operand(left)
        y, iy = self.operand(right)
        self.mark("forward_operators_attempted")
        if kind == "add":
            value, dx, dy = x+y, 1.0, 1.0
        elif kind == "sub":
            value, dx, dy = x-y, 1.0, -1.0
        elif kind == "mul":
            value, dx, dy = x*y, y, x
        elif kind == "div":
            need(y != 0.0, "NONZERO_GRAPH_DIVISOR")
            value = x/y
            dx = 1.0/y if ix is not None else 0.0
            dy = -x/finite(y*y) if iy is not None else 0.0
        else:
            raise ValueError("UNKNOWN_GRAPH_PRIMITIVE")
        parents = tuple((i, v) for i, v in ((ix, dx), (iy, dy)) if i is not None)
        return self.record(value, parents)

    def add(self, left, right): return self.operation("add", left, right)
    def sub(self, left, right): return self.operation("sub", left, right)
    def mul(self, left, right): return self.operation("mul", left, right)
    def div(self, left, right): return self.operation("div", left, right)

    def backward(self, output):
        _, index = self.operand(output)
        need(index is not None and not self.backward_done, "ONE_SCALAR_BACKWARD")
        self.mark("backwards_attempted", cap=128 if self.kind == "BP_GRAPH" else 9)
        # Leaves and intermediates all have adjoints; repeated parent edges are retained.
        adjoints = [0.0 for _ in self.nodes]
        adjoints[index] = 1.0
        for node in reversed(self.nodes):
            self.mark("backward_nodes_visited")
            for parent, coefficient in node.parents:
                self.mark("VJP_edge_contributions_attempted")
                contribution = finite(adjoints[node.index] * coefficient)
                accumulated = finite(adjoints[parent] + contribution)
                adjoints[parent] = accumulated
                self.mark("VJP_edge_contributions_returned")
                self.mark("VJP_binary64_multiplications_and_additions", 2)
        self.adjoints = tuple(adjoints)
        self.backward_done = True
        self.mark("backwards_returned")
        return self.adjoints

    def gradient(self, leaf):
        _, index = self.operand(leaf)
        need(self.backward_done and not leaf.parents and index < self.leaf_count,
             "COMPLETED_LEAF_GRADIENT")
        return finite(self.adjoints[index])

    def close(self):
        """Release node/graph cycles; no additional forward or backward."""
        self.nodes.clear()
        self.adjoints = None

    def stats(self):
        return {"nodes": len(self.nodes), "leaves": self.leaf_count,
                "forward_operators": self.operator_count, "Jacobian_edges": self.edge_count,
                "backward_completed": self.backward_done,
                "uses_closed_form_supervised_gradient": False}

def supervised_graph(graph, parameters, X, b, y, d, center, lambda_half):
    """Trace dot -> residual -> square -> mean plus the fixed quadratic regularizer."""
    n, dimension = len(X), len(parameters)
    need(1 <= n <= 384 and 1 <= dimension <= 12 and len(b) == len(y) == n
         and len(d) == len(center) == dimension
         and all(len(row) == dimension for row in X), "SUPERVISED_GRAPH_SHAPES")
    total = 0.0
    for row, bias, label in zip(X, b, y):
        prediction = 0.0
        for parameter, value in zip(parameters, row):
            prediction = graph.add(prediction, graph.mul(parameter, value))
        residual = graph.sub(graph.add(prediction, bias), label)
        total = graph.add(total, graph.mul(residual, residual))
    fit = graph.div(total, float(2*n))
    penalty = 0.0
    for parameter, scale, origin in zip(parameters, d, center):
        displacement = graph.sub(parameter, origin)
        square = graph.mul(displacement, displacement)
        penalty = graph.add(penalty, graph.mul(scale, square))
    regularizer = graph.mul(lambda_half, penalty)
    return graph.add(fit, regularizer)
