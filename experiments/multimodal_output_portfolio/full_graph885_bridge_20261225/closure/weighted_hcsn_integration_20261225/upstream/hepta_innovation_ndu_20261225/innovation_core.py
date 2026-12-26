"""Twenty-one real QVI states, visible-state actor, and two-point physical noise."""
from dataclasses import dataclass, field
import numpy as np
from innovation_dependencies import core, model, q

PROFILE = "hepta.qvi.public-goal.innovation-ndu.v1.h1.eta4.floor1_16.cap38"
ETA, PRICE, CAP, TICKS, OFFSET = 4., .0005, 38, 16, .25
FLOOR, SOFT_MASS = 1/16, 13/16
DELTA = np.array([.30, -.20, .15, -.25, .35], dtype=np.float64)
DELTA.flags.writeable = False
VISIBLE, MISSING, SHAPES = model.VISIBLE, model.MISSING, model.SHAPES


@dataclass(frozen=True)
class PublicGoal:
    """Public score contract declared before rollout; the generator ignores it.

    This qualification type is not an unknown target for online completion.
    """
    labels: np.ndarray
    image: np.ndarray

    def __post_init__(self):
        labels, image = np.asarray(self.labels), np.asarray(self.image, dtype=np.float64)
        if (labels.ndim != 1 or not len(labels) or labels.dtype.kind not in "iu"
                or np.any(labels < 0) or np.any(labels >= 10)
                or image.shape != (len(labels), 64) or not np.isfinite(image).all()
                or np.any(image < 0) or np.any(image > 1)):
            raise ValueError("public labels and image score contract are invalid")
        labels, image = labels.astype(np.int64, copy=True), image.copy()
        labels.flags.writeable = image.flags.writeable = False
        object.__setattr__(self, "labels", labels)
        object.__setattr__(self, "image", image)


@dataclass
class Node:
    path: tuple
    state: object
    readout: np.ndarray
    actor_features: np.ndarray
    actor_logits: np.ndarray
    soft_policy: np.ndarray
    log_policy: np.ndarray
    policy: np.ndarray
    outputs: np.ndarray
    log_reach: np.ndarray
    segments: dict = field(default_factory=dict)


@dataclass
class Tree(core.Prepared):
    public_goal: PublicGoal
    signed_offsets: dict
    nodes: dict
    profile: str = PROFILE


def forward(parameters, observations, mean, public_goal):
    if not isinstance(public_goal, PublicGoal) or len(public_goal.labels) != len(observations):
        raise ValueError("the complete public score contract must precede rollout")
    prepared = core.prepare(parameters, observations, mean)
    p, x, n = prepared.parameters, prepared.encoded, len(prepared.observed)
    offsets = {(a, sign): OFFSET*np.tanh(p["driver_raw"][a-1]+sign*DELTA)
               for a in (1, 2) for sign in (-1, 1)}
    tree = Tree(**vars(prepared), public_goal=public_goal, signed_offsets=offsets, nodes={})
    initial = q.initial_state(p["body"], x, p["adapter"])

    def visit(path, state, log_reach):
        generation, features = len(path), core.readout(state)
        remaining = CAP-1-(TICKS+1)*generation
        context = np.broadcast_to([generation/2, remaining/CAP], (n, 2))
        actor_features = np.concatenate((features, x, context), axis=1)
        logits = actor_features @ p["actor_w"]+p["actor_b"]
        if not np.isfinite(logits).all() or remaining < 3:
            raise FloatingPointError("invalid visible actor or physical reserve")
        if generation < 2:
            _, soft = model.log_softmax(logits)
            policy = FLOOR+SOFT_MASS*soft
            log_policy = np.log(policy)
        else:
            soft, policy = np.zeros((n, 3)), np.zeros((n, 3))
            log_policy = np.full((n, 3), -np.inf)
            policy[:, 0], log_policy[:, 0] = 1., 0.
        outputs = features @ p["head_w"]+p["head_b"]
        if not np.isfinite(outputs).all():
            raise FloatingPointError("nonfinite all8 decoder output")
        node = Node(path, state, features, actor_features, logits, soft, log_policy,
                    policy, outputs, log_reach)
        tree.nodes[path] = node
        if generation < 2:
            for edge, offset in offsets.items():
                action, _ = edge
                segment = q.rollout(p["body"], x+offset, TICKS, state=state)
                node.segments[edge] = segment
                visit(path+(edge,), segment.state(TICKS), log_reach+log_policy[:, action]-np.log(2.))

    visit((), initial, np.zeros(n))
    mass = sum(np.exp(node.log_reach+node.log_policy[:, 0]) for node in tree.nodes.values())
    if len(tree.nodes) != 21 or not np.allclose(mass, 1., rtol=0, atol=3e-14):
        raise FloatingPointError("the declared 21-state physical law is not normalized")
    return tree


def identical_public_state(left, right):
    """Full-state equality for siblings with one parent, action and clock.

    Immutable observed input, encoded input and public goal are shared. The
    private innovation sign is not part of the publicly observed result class.
    """
    n = len(left.boundary)
    equal = np.ones(n, dtype=bool)
    for a, b in zip(left.arrays(), right.arrays()):
        equal &= np.all(a.reshape(n, -1) == b.reshape(n, -1), axis=1)
    return equal
