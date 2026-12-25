"""Distinct target-free control profile with all8 current boundary readout."""
from dataclasses import dataclass, field
import numpy as np

from base_dependencies import model, objective, q

PROFILE = "hepta.qvi.all-boundary.control.v1.eta4.cap38"
ETA, PRICE, CAP, TICKS, OFFSET = model.ETA, model.PRICE, model.CAP, model.TICKS, model.OFFSET
SHAPES, VISIBLE, MISSING = model.SHAPES, model.VISIBLE, model.MISSING


@dataclass
class Prepared:
    parameters: dict
    observed: np.ndarray
    centered: np.ndarray
    encoder_raw: np.ndarray
    encoded: np.ndarray
    offsets: np.ndarray


@dataclass
class Node:
    path: tuple
    state: object
    readout: np.ndarray
    actor_features: np.ndarray
    actor_logits: np.ndarray
    log_policy: np.ndarray
    policy: np.ndarray
    outputs: np.ndarray
    log_reach: np.ndarray
    segments: dict = field(default_factory=dict)


@dataclass
class Tree(Prepared):
    nodes: dict
    profile: str = PROFILE


def prepare(parameters, observations, observed_mean):
    if set(parameters) != set(SHAPES):
        raise ValueError("all-boundary parameter keys differ")
    p = {k: np.array(v, dtype=np.float64, copy=True) for k, v in parameters.items()}
    if any(v.shape != SHAPES[k] or not np.isfinite(v).all() for k, v in p.items()):
        raise ValueError("invalid all-boundary parameter")
    observed, mean = np.array(observations, dtype=np.float64, copy=True), np.asarray(observed_mean, dtype=np.float64)
    if (observed.ndim != 2 or observed.shape[1] != 64 or len(observed) == 0 or mean.shape != (64,)
            or not np.isfinite(observed).all() or not np.isfinite(mean).all()
            or np.any(observed < 0) or np.any(observed > 1) or np.any(mean < 0) or np.any(mean > 1)
            or np.any(observed[:, MISSING] != 0) or np.any(mean[MISSING] != 0)):
        raise ValueError("only observed masked pixels may enter the all-boundary profile")
    centered = observed-mean
    raw = centered @ p["encoder_w"]+p["encoder_b"]
    if not np.isfinite(raw).all():
        raise FloatingPointError("nonfinite encoder computation")
    return Prepared(p, observed, centered, raw, np.tanh(raw), OFFSET*np.tanh(p["driver_raw"]))


def readout(state):
    return 2*(state.boundary-q.LOW)/q.SPAN-1


def forward(parameters, observed, mean):
    prepared = prepare(parameters, observed, mean)
    p, x, n = prepared.parameters, prepared.encoded, len(prepared.observed)
    tree = Tree(**vars(prepared), nodes={})
    initial = q.initial_state(p["body"], x, p["adapter"])
    def visit(path, state, log_reach):
        generation, features = len(path), readout(state)
        remaining = CAP-1-(TICKS+1)*generation
        context = np.broadcast_to([generation/2, remaining/CAP], (n, 2))
        actor_features = np.concatenate((features, x, context), axis=1)
        logits = actor_features @ p["actor_w"]+p["actor_b"]
        if not np.isfinite(logits).all() or remaining < 3:
            raise FloatingPointError("invalid all-boundary actor or reserve")
        if generation < 2:
            log_policy, policy = model.log_softmax(logits)
        else:
            log_policy, policy = np.full((n, 3), -np.inf), np.zeros((n, 3))
            log_policy[:, 0], policy[:, 0] = 0., 1.
        outputs = features @ p["head_w"]+p["head_b"]
        if not np.isfinite(outputs).all():
            raise FloatingPointError("nonfinite all-boundary decoder")
        node = Node(path, state, features, actor_features, logits, log_policy, policy, outputs, log_reach)
        tree.nodes[path] = node
        if generation < 2:
            for action in (1, 2):
                segment = q.rollout(p["body"], x+prepared.offsets[action-1], TICKS, state=state)
                node.segments[action] = segment
                visit(path+(action,), segment.state(TICKS), log_reach+log_policy[:, action])
    visit((), initial, np.zeros(n))
    mass = sum(np.exp(node.log_reach+node.log_policy[:, 0]) for node in tree.nodes.values())
    if not np.allclose(mass, 1., rtol=0, atol=2e-14):
        raise FloatingPointError("all-boundary finite tree is not normalized")
    return tree


def evaluate(tree, labels, targets):
    if getattr(tree, "profile", None) != PROFILE:
        raise ValueError("a legacy readout tree cannot be reinterpreted as all-boundary")
    return objective.evaluate(tree, labels, targets)
