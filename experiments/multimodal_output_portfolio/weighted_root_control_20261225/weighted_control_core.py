"""Target-free depth-two full-QVI tree under a distinct cap40 profile."""
from dataclasses import dataclass, field
import numpy as np
from weighted_control_dependencies import dep, physical, model, q
from weighted_visible_kernel import FrozenVisibleKernel

PROFILE = "hepta.qvi.weighted-visible-control.v1.h1.eta4.floor1_16.cap40"
ETA, PRICE, CAP, TICKS, OFFSET = 4., .0005, 40, 16, .25
INIT_UNITS, EMIT_UNITS, KERNEL_UNITS, REFINE_UNITS = 1, 3, 1, 18
ACTION_FLOOR, ACTION_INTERIOR = 1/16, 13/16
if (ETA, PRICE, TICKS, OFFSET, ACTION_FLOOR, ACTION_INTERIOR) != (
        dep.old_core.ETA, dep.old_core.PRICE, dep.old_core.TICKS,
        dep.old_core.OFFSET, dep.old_core.FLOOR, dep.old_core.SOFT_MASS):
    raise RuntimeError("the original actor/terminal pullbacks have incompatible constants")
DELTA = np.array([.30, -.20, .15, -.25, .35], dtype=np.float64)
DELTA.flags.writeable = False
SHAPES, VISIBLE, MISSING = model.SHAPES, model.VISIBLE, model.MISSING


def remaining(generation):
    if type(generation) is not int or not 0 <= generation <= 2:
        raise ValueError("this profile has exactly two possible refinements")
    return CAP-INIT_UNITS-REFINE_UNITS*generation


def work(generation):
    remaining(generation)
    return INIT_UNITS+REFINE_UNITS*generation+EMIT_UNITS


def actor(parameters, features, encoded, generation):
    n = len(features)
    clock = np.broadcast_to([generation/2, remaining(generation)/CAP], (n, 2))
    inputs = np.concatenate((features, encoded, clock), axis=1)
    logits = inputs @ parameters["actor_w"]+parameters["actor_b"]
    if not np.isfinite(logits).all():
        raise FloatingPointError("nonfinite visible actor logits")
    if generation < 2:
        _, soft = model.log_softmax(logits)
        policy = ACTION_FLOOR+ACTION_INTERIOR*soft
        log_policy = np.log(policy)
    else:
        soft, policy = np.zeros((n, 3)), np.zeros((n, 3))
        log_policy = np.full((n, 3), -np.inf)
        policy[:, 0], log_policy[:, 0] = 1., 0.
    return inputs, logits, soft, policy, log_policy


@dataclass
class Node:
    path: tuple
    state: object
    readout: np.ndarray
    actor_features: np.ndarray
    actor_logits: np.ndarray
    soft_policy: np.ndarray
    policy: np.ndarray
    log_policy: np.ndarray
    outputs: np.ndarray
    log_reach: np.ndarray
    signals: dict = field(default_factory=dict)
    segments: dict = field(default_factory=dict)


@dataclass
class Tree(physical.Prepared):
    visible_kernel: object
    signed_offsets: dict
    nodes: dict
    ledger: dict
    profile: str = PROFILE


def forward(parameters, observed, mean, visible_kernel):
    if type(visible_kernel) is not FrozenVisibleKernel:
        raise ValueError("a separately declared frozen visible kernel is required")
    visible_kernel.check()
    prepared = physical.prepare(parameters, observed, mean)
    p, x, n = prepared.parameters, prepared.encoded, len(prepared.observed)
    offsets = {(a, sign): OFFSET*np.tanh(p["driver_raw"][a-1]+sign*DELTA)
               for a in (1, 2) for sign in (-1, 1)}
    ledger = {"encoder_examples": n, "initial_state_examples": n,
              "controller_examples": 0, "terminal_head_examples": 0,
              "visible_kernel_examples": 0, "qvi_tick_examples": 0,
              "physical_edges": 0, "forced_emit_controller_examples": 0}
    tree = Tree(**vars(prepared), visible_kernel=visible_kernel,
                signed_offsets=offsets, nodes={}, ledger=ledger)
    initial = q.initial_state(p["body"], x, p["adapter"])

    def visit(path, state, log_reach):
        generation, features = len(path), physical.readout(state)
        if remaining(generation) < EMIT_UNITS:
            raise ValueError("the current output reserve is unavailable")
        inputs, logits, soft, policy, logs = actor(p, features, x, generation)
        outputs = features @ p["head_w"]+p["head_b"]
        if not np.isfinite(outputs).all():
            raise FloatingPointError("nonfinite original token/image head")
        node = Node(path, state, features, inputs, logits, soft, policy, logs,
                    outputs, log_reach)
        tree.nodes[path] = node
        ledger["controller_examples"] += n
        ledger["terminal_head_examples"] += n
        if generation == 2:
            ledger["forced_emit_controller_examples"] += n
            return
        if remaining(generation) < REFINE_UNITS+EMIT_UNITS:
            raise ValueError("a refinement would consume the final output reserve")
        for action in (1, 2):
            signal = visible_kernel.evaluate(inputs, action)
            node.signals[action] = signal
            ledger["visible_kernel_examples"] += n
            for sign in (-1, 1):
                mass = signal.probability_plus if sign == 1 else 1-signal.probability_plus
                segment = q.rollout(p["body"], x+offsets[action, sign], TICKS, state=state)
                node.segments[action, sign] = segment
                ledger["qvi_tick_examples"] += n*TICKS
                ledger["physical_edges"] += n
                visit(path+((action, sign),), segment.state(TICKS),
                      log_reach+logs[:, action]+np.log(mass))

    visit((), initial, np.zeros(n))
    mass = sum(np.exp(node.log_reach+node.log_policy[:, 0]) for node in tree.nodes.values())
    if len(tree.nodes) != 21 or not np.allclose(mass, 1., rtol=0, atol=3e-14):
        raise FloatingPointError("the actual visible-result terminal law is not normalized")
    return tree
