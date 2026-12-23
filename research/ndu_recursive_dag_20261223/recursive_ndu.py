"""Finite-DAG recursive entropic NDU value and first-order pullback.

Pure Python float64; no model, terminal-law solver, optimizer or target inference.
See README_ZH.md for the bounded numerical domain and real-function derivatives.
"""
from dataclasses import dataclass
import math

MAX_NODES, MAX_EDGES = 128, 4096
MAX_VALUE, MAX_SCALE, MAX_LOGIT = 1_000_000.0, 8.0, 16.0
MIN_KAPPA, MAX_KAPPA, MAX_RISK_SPAN = 2.0**-20, 64.0, 128.0


def _need(ok, message):
    if not ok:
        raise ValueError(message)


def _number(x, name, bound=MAX_VALUE):
    _need(type(x) in (int, float), name + ": real scalar, not bool")
    _need(abs(x) <= bound and math.isfinite(x), name + ": numerical domain")
    return float(x)


def _finite(x):
    if not math.isfinite(x):
        raise FloatingPointError("Non-finite intermediate or cotangent")
    return x


def _key(x):
    return type(x) is str and 0 < len(x) <= 128 and x.isascii()


@dataclass(frozen=True)
class Edge:
    child: object
    r: float
    beta: float = 0.0
    logit: float = 0.0


@dataclass(frozen=True)
class Action:
    key: str
    logit: float
    edges: tuple


@dataclass(frozen=True)
class Node:
    key: str
    c: float
    gamma: float
    kappa: float
    actions: tuple


@dataclass(frozen=True)
class _Local:
    node: Node
    value: float
    ce: float
    pi: tuple
    kernels: tuple
    physical: tuple
    product_mass: float
    tilted: tuple
    x: tuple
    child_values: tuple
    joint_logit_gradient: tuple
    kappa_gradient: float


@dataclass(frozen=True)
class Tape:
    root: str
    nodes: tuple

    @property
    def value(self):
        return self.nodes[-1].value

    def values(self):
        return {row.node.key: row.value for row in self.nodes}


@dataclass(frozen=True)
class NodeGradient:
    key: str
    value_adjoint: float
    c: float
    gamma: float
    kappa: float
    r: tuple
    beta: tuple
    policy_logits: tuple
    kernel_logits: tuple


@dataclass(frozen=True)
class Pullback:
    nodes: tuple

    def by_key(self):
        return {row.key: row for row in self.nodes}


def _normalize(weights):
    total = math.fsum(weights)
    _need(math.isfinite(total) and total > 0, "Positive finite total mass")
    p = tuple(x / total for x in weights)
    _need(all(math.isfinite(x) and x > 0 for x in p), "Positive representable support")
    _need(abs(math.fsum(p) - 1.0) <= 4e-15, "Probability normalization")
    return p, total


def _softmax(logits):
    shift = max(logits)
    return _normalize(tuple(math.exp(x - shift) for x in logits))[0]


def _exprel(x):
    return 1.0 if x == 0.0 else math.expm1(x) / x


def _kl_kernel(v):
    """[exp(v)*v - expm1(v)] / v**2, continuously 1/2 at zero."""
    if abs(v) <= 0.125:
        # n=2..14 Taylor series; analytic truncation error <3e-23 on this range.
        result = 0.0
        for n in range(14, 1, -1):
            result = (n - 1) / math.factorial(n) + v * result
        return result
    return (v * math.exp(v) - math.expm1(v)) / (v * v)


def _ce(p, x, kappa):
    lo, hi = min(x), max(x)
    span = hi - lo
    _need(kappa * span <= MAX_RISK_SPAN, "Risk times realized payoff span exceeds 128")
    d = tuple(y - lo for y in x)
    if kappa == 0.0:
        shift = math.fsum(prob * y for prob, y in zip(p, d))
        w = p
    else:
        u = tuple(-kappa * y for y in d)
        # E[expm1(-k*d)] = -k*A. This avoids losing a tiny weighted product.
        a = math.fsum(prob * y * _exprel(v) for prob, y, v in zip(p, d, u))
        delta = -kappa * a
        log_terms = tuple(math.log(prob) + v for prob, v in zip(p, u))
        if delta > -0.5:
            ratio = 1.0 if delta == 0.0 else math.log1p(delta) / delta
            shift = a * ratio
        else:
            m = max(log_terms)
            log_z = m + math.log(math.fsum(math.exp(z - m) for z in log_terms))
            log_z -= math.log(math.fsum(p))
            shift = -log_z / kappa
        w = _softmax(log_terms)
    t = tuple(shift - y for y in d)  # CE-X with the common lo cancelled.
    v = tuple(kappa * y for y in t)
    score = tuple(-prob * y * _exprel(z) for prob, y, z in zip(p, t, v))
    dk = -math.fsum(prob * y * y * _kl_kernel(z) for prob, y, z in zip(p, t, v))
    q = _finite(lo + shift)
    _need(all(math.isfinite(z) for z in (*w, *score, dk)), "CE derivative domain")
    return q, w, score, dk


def _prepare(nodes, root):
    _need(type(nodes) is tuple and 0 < len(nodes) <= MAX_NODES, "Immutable bounded node tuple")
    index = {}
    for node in nodes:
        _need(type(node) is Node and _key(node.key) and node.key not in index, "Unique immutable nodes")
        index[node.key] = node
    _need(type(root) is str and root in index, "Known root")
    children, parents = {k: set() for k in index}, {k: set() for k in index}
    count = 0
    for node in nodes:
        _number(node.c, "c")
        _need(0 <= _number(node.gamma, "gamma", MAX_SCALE), "Nonnegative gamma")
        k = _number(node.kappa, "kappa", MAX_KAPPA)
        _need(k == 0 or MIN_KAPPA <= k <= MAX_KAPPA, "kappa is 0 or in [2^-20,64]")
        _need(type(node.actions) is tuple and len(node.actions) > 0, "Immutable nonempty action support")
        names = set()
        for action in node.actions:
            _need(type(action) is Action and _key(action.key) and action.key not in names, "Unique actions")
            names.add(action.key)
            _number(action.logit, "policy logit", MAX_LOGIT)
            _need(type(action.edges) is tuple and len(action.edges) > 0, "Immutable conditional support")
            count += len(action.edges)
            _need(count <= MAX_EDGES, "Edge budget")
            for edge in action.edges:
                _need(type(edge) is Edge, "Immutable Edge")
                _number(edge.r, "reward")
                _need(0 <= _number(edge.beta, "beta", MAX_SCALE), "Nonnegative beta")
                _number(edge.logit, "kernel logit", MAX_LOGIT)
                if edge.child is None:
                    _need(edge.beta == 0, "Terminal reward is paid once; terminal beta is fixed zero")
                else:
                    _need(type(edge.child) is str and edge.child in index, "Known successor")
                    children[node.key].add(edge.child)
                    parents[edge.child].add(node.key)
    reached, pending = set(), [root]
    while pending:
        key = pending.pop()
        if key not in reached:
            reached.add(key)
            pending.extend(children[key])
    _need(reached == set(index), "No unreachable supplied nodes")
    remaining = {key: len(value) for key, value in children.items()}
    ready = sorted(key for key, value in remaining.items() if value == 0)
    order = []
    while ready:
        key = ready.pop(0)
        order.append(index[key])
        for parent in sorted(parents[key]):
            remaining[parent] -= 1
            if remaining[parent] == 0:
                ready.append(parent)
                ready.sort()
    _need(len(order) == len(nodes) and order[-1].key == root, "Finite acyclic graph")
    return order


def forward(nodes, root):
    """Evaluate a fixed support, fixed parameter DAG; root aggregation is explicit."""
    order, values, rows = _prepare(nodes, root), {}, []
    for node in order:
        pi = _softmax(tuple(float(a.logit) for a in node.actions))
        kernels = tuple(_softmax(tuple(float(e.logit) for e in a.edges)) for a in node.actions)
        products, xs, continuation = [], [], []
        for pa, action, kernel in zip(pi, node.actions, kernels):
            for pe, edge in zip(kernel, action.edges):
                child = 0.0 if edge.child is None else values[edge.child]
                continuation.append(child)
                xs.append(_number(edge.r + edge.beta * child, "realized X"))
                products.append(pa * pe)
        p, product_mass = _normalize(products)
        _need(abs(product_mass - 1.0) <= 4e-15, "Physical pi*K roundoff mass")
        q, w, scores, dk = _ce(p, tuple(xs), float(node.kappa))
        value = _number(node.c + node.gamma * q, "realized V")
        values[node.key] = value
        rows.append(_Local(node, value, q, pi, kernels, p, product_mass, w,
                           tuple(xs), tuple(continuation), scores, dk))
    return Tape(root, tuple(rows))


def pullback(tape, seed=1.0):
    """Real-CE partial derivatives on fixed support, not the literal float program."""
    _need(type(tape) is Tape and tape.nodes and tape.nodes[-1].node.key == tape.root, "Forward Tape")
    seed = _number(seed, "root cotangent")
    incoming = {row.node.key: [] for row in tape.nodes}
    incoming[tape.root].append(seed)
    result = {}
    for row in reversed(tape.nodes):
        node = row.node
        bar = _finite(math.fsum(incoming[node.key]))
        scale = _finite(bar * node.gamma)
        total_score = math.fsum(row.joint_logit_gradient)
        rewards, discounts, kernel_scores, policy_scores = [], [], [], []
        offset = 0
        for pa, action, kernel in zip(row.pi, node.actions, row.kernels):
            size = len(action.edges)
            group_score = math.fsum(row.joint_logit_gradient[offset:offset + size])
            policy_scores.append(_finite(scale * (group_score - pa * total_score)))
            dr, db, dz = [], [], []
            for j, (ke, edge) in enumerate(zip(kernel, action.edges), offset):
                dx = _finite(scale * row.tilted[j])
                dr.append(dx)
                db.append(_finite(dx * row.child_values[j]) if edge.child is not None else 0.0)
                dz.append(_finite(scale * (row.joint_logit_gradient[j] - ke * group_score)))
                if edge.child is not None:
                    incoming[edge.child].append(_finite(dx * edge.beta))
            rewards.append(tuple(dr)); discounts.append(tuple(db)); kernel_scores.append(tuple(dz))
            offset += size
        result[node.key] = NodeGradient(node.key, bar, bar, _finite(bar * row.ce),
            _finite(scale * row.kappa_gradient), tuple(rewards), tuple(discounts),
            tuple(policy_scores), tuple(kernel_scores))
    return Pullback(tuple(result[row.node.key] for row in tape.nodes))
