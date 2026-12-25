"""Target-free 21-state QVI assembly bound to a visible complete target law."""
from dataclasses import dataclass
import numpy as np
from conditional_dependencies import old_core as previous, physics, model, q
from target_law import JointTargetLaw

PROFILE = "hepta.qvi.conditional-target.innovation-ndu.v1.h1.eta4.floor1_16.cap38"
ETA, PRICE, CAP, TICKS, OFFSET = previous.ETA, previous.PRICE, previous.CAP, previous.TICKS, previous.OFFSET
FLOOR, SOFT_MASS, DELTA = previous.FLOOR, previous.SOFT_MASS, previous.DELTA
VISIBLE, MISSING, SHAPES = previous.VISIBLE, previous.MISSING, previous.SHAPES
Node = previous.Node


@dataclass
class Tree(physics.Prepared):
    target_law: JointTargetLaw
    signed_offsets: dict
    nodes: dict
    profile: str = PROFILE


def forward(parameters, observations, mean, law):
    if not isinstance(law, JointTargetLaw):
        raise ValueError("a predeclared visible joint law, never a realized target, is required")
    law.validate_for(observations)
    prepared = physics.prepare(parameters, observations, mean)
    p, x, n = prepared.parameters, prepared.encoded, len(prepared.observed)
    offsets = {(a, sign): OFFSET*np.tanh(p["driver_raw"][a-1]+sign*DELTA)
               for a in (1, 2) for sign in (-1, 1)}
    tree = Tree(**vars(prepared), target_law=law, signed_offsets=offsets, nodes={})
    initial = q.initial_state(p["body"], x, p["adapter"])

    def visit(path, state, log_reach):
        generation, features = len(path), physics.readout(state)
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
