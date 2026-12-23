"""CPU/F64 first-order Torch bridge to the admitted recursive_ndu backend.

No certainty-equivalent kernel is copied here. The actual backend Tape from
forward is consumed by its original pullback. Fixed topology and scalar slots
are explicit; the caller controls which native Torch tensors require gradients.
"""
from dataclasses import dataclass, field
import torch
from torch.autograd.function import once_differentiable
import recursive_ndu as backend


@dataclass(frozen=True)
class Slot:
    node: str
    field: str
    action: int = -1
    edge: int = -1


@dataclass(frozen=True)
class Layout:
    """Nodes sort by key; action and edge order stay exactly as in the template."""
    template: tuple
    root: str
    slots: tuple = field(init=False)
    initial: tuple = field(init=False)
    terminal_beta_indices: tuple = field(init=False)

    def __post_init__(self):
        # Admission only: no CE evaluation or backward call is made here.
        nodes = tuple(sorted(backend._prepare(self.template, self.root),
                             key=lambda node: node.key))
        slots, values, terminal = [], [], []

        def add(node, name, value, action=-1, edge=-1):
            slots.append(Slot(node, name, action, edge))
            values.append(float(value))

        for node in nodes:
            for name in ("c", "gamma", "kappa"):
                add(node.key, name, getattr(node, name))
            for ai, action in enumerate(node.actions):
                add(node.key, "policy_logits", action.logit, ai)
                for ei, edge in enumerate(action.edges):
                    add(node.key, "r", edge.r, ai, ei)
                    if edge.child is None:
                        terminal.append(len(slots))
                    add(node.key, "beta", edge.beta, ai, ei)
                    add(node.key, "kernel_logits", edge.logit, ai, ei)
        object.__setattr__(self, "template", nodes)
        object.__setattr__(self, "slots", tuple(slots))
        object.__setattr__(self, "initial", tuple(values))
        object.__setattr__(self, "terminal_beta_indices", tuple(terminal))

    def index(self, node, name, action=-1, edge=-1):
        return self.slots.index(Slot(node, name, action, edge))

    def nodes(self, values):
        """Rebuild the same topology from a length-matched scalar sequence.

        Numeric admission, including terminal beta=0 and realized value bounds,
        remains the responsibility of the original backend forward.
        """
        if len(values) != len(self.slots):
            raise ValueError("Exactly one scalar per fixed slot is required")
        offset, nodes = 0, []
        for node in self.template:
            c, gamma, kappa = values[offset:offset+3]
            offset += 3
            actions = []
            for action in node.actions:
                policy_logit = values[offset]
                offset += 1
                edges = []
                for edge in action.edges:
                    r, beta, kernel_logit = values[offset:offset+3]
                    offset += 3
                    edges.append(backend.Edge(edge.child, r, beta, kernel_logit))
                actions.append(backend.Action(action.key, policy_logit, tuple(edges)))
            nodes.append(backend.Node(node.key, c, gamma, kappa, tuple(actions)))
        if offset != len(values):
            raise AssertionError("Layout consumption mismatch")
        return tuple(nodes)

    def flatten_pullback(self, pullback):
        rows, result = pullback.by_key(), []
        for slot in self.slots:
            row = rows[slot.node]
            value = getattr(row, slot.field)
            if slot.action >= 0:
                value = value[slot.action]
            if slot.edge >= 0:
                value = value[slot.edge]
            result.append(value)
        return tuple(result)


def _tensor(value, shape, name):
    if (not isinstance(value, torch.Tensor) or value.layout != torch.strided
            or value.device.type != "cpu" or value.dtype != torch.float64
            or tuple(value.shape) != tuple(shape)):
        raise ValueError(name + " requires an exact-shape strided CPU/F64 tensor")
    if not bool(torch.isfinite(value).all().item()):
        raise ValueError(name + " requires finite words")


class _Value(torch.autograd.Function):
    @staticmethod
    def forward(ctx, layout, parameters):
        if type(layout) is not Layout:
            raise TypeError("An admitted immutable Layout is required")
        _tensor(parameters, (len(layout.slots),), "parameters")
        # New Python floats cannot alias or mutate the saved numerical Tape.
        values = tuple(parameters.detach().contiguous().tolist())
        tape = backend.forward(layout.nodes(values), layout.root)
        ctx.layout, ctx.tape = layout, tape
        ctx.save_for_backward(parameters)
        return torch.tensor(tape.value, dtype=torch.float64, device="cpu")

    @staticmethod
    @once_differentiable
    def backward(ctx, cotangent):
        # Reading saved_tensors invokes Torch's in-place version guard.
        (parameters,) = ctx.saved_tensors
        _tensor(cotangent, (), "root cotangent")
        adjoint = backend.pullback(ctx.tape, float(cotangent.item()))
        gradient = ctx.layout.flatten_pullback(adjoint)
        return None, torch.tensor(gradient, dtype=parameters.dtype,
                                  device=parameters.device)


def value(layout, parameters):
    """Return one scalar NDU value; first-order real-family pullback only.

    Compose parameters with torch.stack to retain model/tensor aliases and native
    summation of their cotangents. Terminal beta slots must remain constant zero.
    Kappa sensitivities are available, but preference calibration is external:
    this bridge does not make kappa a free model-optimization parameter.
    """
    return _Value.apply(layout, parameters)
