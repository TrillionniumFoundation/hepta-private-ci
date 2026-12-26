"""Complete four-output two-refinement trees; no target or evaluator input."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import math
import torch
import neural_media_codecs as codec
from neural_media_tree import integer_policy
from stateful_phase_media import StatefulPhaseMedia, PublicProjection
from memory_codec import compose
import memory_soft

ACTUAL = "actual-count16"
SOFT = "soft-continuous-floor"


def tensor_bytes(value):
    return value.detach().contiguous().numpy().tobytes(order="C")


@dataclass(frozen=True)
class Output:
    mode: int
    source: int
    innovation: int
    raw: object
    decoded: object
    feedback: torch.Tensor
    head_sha256: str


@dataclass(frozen=True)
class Node:
    state: object
    policy: object
    policy_words: bytes
    cache: tuple
    history: tuple


@dataclass(frozen=True)
class Leaf:
    cache: tuple
    path: tuple
    probability: object

    @property
    def depth(self):
        return 0 if self.path == (4,) else 1 if len(self.path) == 3 else 2


@dataclass(frozen=True)
class Tree:
    representation: str
    decoder: str
    memories: tuple
    nodes: tuple
    outputs: tuple
    leaves: tuple
    steps: tuple
    input_identity: tuple


def generate(model, embedding, mask, body, projection, memories, *, representation, decoder):
    if type(model) is not StatefulPhaseMedia or type(projection) is not PublicProjection:
        raise TypeError("Original exact stateful owner and projection required")
    if representation not in (ACTUAL, SOFT) or decoder not in ("legacy", "memory"):
        raise ValueError("Explicit new representation and decoder profile")
    if representation == SOFT and decoder != "memory":
        raise ValueError("This new soft profile only defines the memory decoder")
    if tuple(m.mode for m in memories) != (0, 1, 2, 3):
        raise ValueError("Four ordered observed memories required")
    identity = (hashlib.sha256(tensor_bytes(embedding)).hexdigest(),
                hashlib.sha256(tensor_bytes(mask)).hexdigest(), *(m.sha256 for m in memories))
    context = torch.no_grad() if representation == ACTUAL else torch.enable_grad()
    with context:
        tree = _generate(model, embedding, mask, body, projection, memories,
                         representation, decoder, identity)
    after = (hashlib.sha256(tensor_bytes(embedding)).hexdigest(),
             hashlib.sha256(tensor_bytes(mask)).hexdigest(), *(m.sha256 for m in memories))
    if after != identity:
        raise ValueError("Observed inputs changed during generation")
    return tree


def _generate(model, embedding, mask, body, projection, memories, representation, decoder, identity):
    actual = representation == ACTUAL
    root = model.begin(embedding, mask, body)
    nodes, outputs, leaves, steps = [], [], [], []

    def emit(state, source, mode, sign):
        head = model.head(state, mode, sign)
        digest = hashlib.sha256(tensor_bytes(head)).hexdigest()
        if actual:
            if decoder == "memory":
                raw, decoded = compose(memories[mode], head)
            else:
                raw = codec.emit(mode, head.argmax(-1).tolist() if mode == 0 else head.tolist())
                decoded = codec.decode(mode, raw)
            feedback = torch.tensor(codec.feedback(mode, decoded), dtype=torch.float64)
        else:
            raw, decoded = None, memory_soft.decode(memories[mode], head)
            feedback = decoded.feedback
        index = len(outputs)
        outputs.append(Output(mode, source, sign, raw, decoded, feedback, digest))
        return index

    def decision(state, cache, history):
        if actual:
            words = model.policy(state)
            counts, _ = integer_policy(words)
            policy = tuple(Fraction(k, 16) for k in counts)
        else:
            words = model.policy_logits(state).to(torch.float64)
            policy = 1/16 + (11/16)*torch.softmax(words, dim=0)
        index = len(nodes)
        nodes.append(Node(state, policy, tensor_bytes(words), tuple(cache), history))
        return index, policy

    def leaf(cache, path, probability):
        if tuple(outputs[i].mode for i in cache) != (0, 1, 2, 3):
            raise AssertionError("Every terminal delivers four actual or four soft outputs")
        leaves.append(Leaf(tuple(cache), tuple(path), probability))

    initial = tuple(emit(root, 0, mode, 0) for mode in range(4))
    root_index, p = decision(root, initial, ())
    if root_index != 0:
        raise AssertionError("Root node index")
    leaf(initial, (4,), p[4])
    for action in range(4):
        for sign in (-1, 1):
            first = emit(root, 0, action, sign)
            cache = list(initial)
            cache[action] = first
            output = outputs[first]
            step = model.observe(root, action, output.feedback, body, projection,
                                 kind="serialized_feedback" if actual else "differentiable_feedback",
                                 payload=output.raw)
            if not step.phase_advanced or step.state.remaining != 1:
                raise AssertionError("Exactly one actual full-state continuation")
            steps.append(step)
            child, q = decision(step.state, cache, ((action, first),))
            leaf(cache, (action, sign, 4), p[action]*q[4]/2)
            for last in range(4):
                for innovation in (-1, 1):
                    pid = emit(step.state, child, last, innovation)
                    final = list(cache)
                    final[last] = pid
                    if actual:
                        endpoint = model.observe(step.state, last, outputs[pid].feedback,
                            body, projection, kind="serialized_feedback", payload=outputs[pid].raw)
                        if endpoint.phase_advanced or not endpoint.state.done:
                            raise AssertionError("Last output has no unused carry")
                    leaf(final, (action, sign, last, innovation), p[action]*q[last]/4)
    if (len(nodes), len(outputs), len(leaves), len(steps)) != (9, 76, 73, 8):
        raise AssertionError("Complete inherited 4+8+64 output law")
    if actual:
        if sum(x.probability for x in leaves) != 1 or any(
                (x.probability*1024).denominator != 1 for x in leaves):
            raise AssertionError("Exact complete count16 terminal probability law")
    elif not math.isclose(float(torch.stack([x.probability for x in leaves]).sum().detach()),
                          1., rel_tol=0., abs_tol=2e-14):
        raise AssertionError("Complete differentiable finite law")
    return Tree(representation, decoder, memories, tuple(nodes), tuple(outputs),
                tuple(leaves), tuple(steps), identity)
