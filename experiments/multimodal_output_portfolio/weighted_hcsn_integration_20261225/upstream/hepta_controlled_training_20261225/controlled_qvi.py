"""Target-free forward tree: true QVI carry, bounded drivers, shared actor."""
from dataclasses import dataclass, field
import numpy as np
from physics import q

ETA, PRICE, CAP, TICKS, OFFSET = 4., .0005, 38, 16, .25
VISIBLE = ((np.indices((8, 8)).sum(axis=0) % 2) == 0).ravel()
MISSING = ~VISIBLE
SHAPES = {"encoder_w": (64, 5), "encoder_b": (5,), "body": (76,),
          "adapter": (8, 6), "driver_raw": (2, 5), "actor_w": (15, 3),
          "actor_b": (3,), "head_w": (8, 42), "head_b": (42,)}


def initialize(seed, teacher_body):
    rng = np.random.default_rng(seed)
    return {"encoder_w": rng.normal(0, 1/8, (64, 5)), "encoder_b": np.zeros(5),
            "body": np.array(teacher_body, dtype=np.float64, copy=True),
            "adapter": np.zeros((8, 6)), "driver_raw": rng.normal(0, .2, (2, 5)),
            "actor_w": rng.normal(0, .3, (15, 3)), "actor_b": np.zeros(3),
            "head_w": rng.normal(0, .25, (8, 42)), "head_b": np.zeros(42)}


def tanh_derivative(raw):
    return 4*q.sigmoid_derivative(2*np.asarray(raw))


def log_softmax(logits):
    if not np.isfinite(logits).all():
        raise FloatingPointError("nonfinite categorical logits")
    shifted = logits-logits.max(axis=1, keepdims=True)
    weights = np.exp(shifted)
    probabilities = weights/weights.sum(axis=1, keepdims=True)
    if np.any(probabilities == 0):
        raise FloatingPointError("categorical support underflow")
    return shifted-np.log(weights.sum(axis=1, keepdims=True)), probabilities


@dataclass
class Node:
    path: tuple
    state: object
    cumulative: np.ndarray
    readout: np.ndarray
    actor_features: np.ndarray
    actor_logits: np.ndarray
    log_policy: np.ndarray
    policy: np.ndarray
    outputs: np.ndarray
    log_reach: np.ndarray
    segments: dict = field(default_factory=dict)

    @property
    def ticks(self):
        return TICKS*len(self.path)

    @property
    def remaining_budget(self):
        return CAP-1-(TICKS+1)*len(self.path)


@dataclass
class Tree:
    parameters: dict
    observed: np.ndarray
    centered: np.ndarray
    encoder_raw: np.ndarray
    encoded: np.ndarray
    offsets: np.ndarray
    nodes: dict


def readout(state, cumulative, generation):
    final = 2*(state.boundary[:, 4:]-q.LOW)/q.SPAN-1
    mean = final if generation == 0 else cumulative/(TICKS*generation)
    return np.concatenate((mean, final), axis=1)


def work(generation, *, dynamic=True):
    return 3+TICKS*generation+(generation+1 if dynamic else 0)


def forward(parameters, observed_images, observed_mean):
    """No labels or evaluation targets are admitted to the forward graph."""
    if set(parameters) != set(SHAPES):
        raise ValueError("controlled model parameter keys differ")
    p = {name: np.array(value, dtype=np.float64, copy=True) for name, value in parameters.items()}
    if any(value.shape != SHAPES[name] or not np.isfinite(value).all() for name, value in p.items()):
        raise ValueError("invalid controlled parameter array")
    observed = np.array(observed_images, dtype=np.float64, copy=True)
    mean = np.asarray(observed_mean, dtype=np.float64)
    if (observed.ndim != 2 or observed.shape[1] != 64 or len(observed) == 0
            or mean.shape != (64,) or not np.isfinite(observed).all() or not np.isfinite(mean).all()
            or np.any(observed < 0) or np.any(observed > 1)
            or np.any(mean < 0) or np.any(mean > 1)
            or np.any(observed[:, MISSING] != 0) or np.any(mean[MISSING] != 0)):
        raise ValueError("only finite observed masked images may enter inference")
    centered = observed-mean
    encoder_raw = centered @ p["encoder_w"]+p["encoder_b"]
    if not np.isfinite(encoder_raw).all():
        raise FloatingPointError("nonfinite encoder computation")
    encoded = np.tanh(encoder_raw)
    offsets = OFFSET*np.tanh(p["driver_raw"])
    initial = q.initial_state(p["body"], encoded, p["adapter"])
    tree = Tree(p, observed, centered, encoder_raw, encoded, offsets, {})
    n = len(observed)

    def build(path, state, cumulative, log_reach):
        generation = len(path)
        features = readout(state, cumulative, generation)
        budget = CAP-(1+(TICKS+1)*generation)
        context = np.broadcast_to([generation/2, budget/CAP], (n, 2))
        actor_features = np.concatenate((features, encoded, context), axis=1)
        actor_logits = actor_features @ p["actor_w"]+p["actor_b"]
        if not np.isfinite(actor_logits).all():
            raise FloatingPointError("nonfinite actor computation")
        if generation < 2:
            log_policy, policy = log_softmax(actor_logits)
        else:
            log_policy, policy = np.full((n, 3), -np.inf), np.zeros((n, 3))
            log_policy[:, 0], policy[:, 0] = 0., 1.
        node = Node(path, state, cumulative, features, actor_features, actor_logits,
                    log_policy, policy, features @ p["head_w"]+p["head_b"], log_reach)
        tree.nodes[path] = node
        if budget < 3 or not np.isfinite(node.outputs).all():
            raise FloatingPointError("invalid terminal reserve or decoder output")
        if generation < 2:
            for action in (1, 2):
                segment = q.rollout(p["body"], encoded+offsets[action-1], TICKS, state=state)
                node.segments[action] = segment
                total = cumulative.copy()
                for tick in segment.steps:
                    total += 2*(tick.state.boundary[:, 4:]-q.LOW)/q.SPAN-1
                build(path+(action,), segment.state(TICKS), total, log_reach+log_policy[:, action])

    build((), initial, np.zeros((n, 4)), np.zeros(n))
    path_mass = sum(np.exp(node.log_reach+node.log_policy[:, 0]) for node in tree.nodes.values())
    if not np.allclose(path_mass, 1., rtol=0, atol=2e-14):
        raise FloatingPointError("finite policy tree is not normalized")
    return tree
