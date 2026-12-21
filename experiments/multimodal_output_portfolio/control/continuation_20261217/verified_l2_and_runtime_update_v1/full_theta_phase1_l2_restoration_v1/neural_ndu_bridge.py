"""First-order neural-output bridge for a fixed finite recursive-NDU graph.

The caller supplies differentiable terminal utilities and unnormalized edge
weights from one shared model. No node is independently optimized here.
Profiles are fixed hyperparameters. Discrete sampling, topology changes,
quantizers, learned profiles and higher-order derivatives are outside this API.
"""
from dataclasses import dataclass
from math import isfinite
from typing import Mapping

import recursive_ndu_adjoint as core


@dataclass(frozen=True)
class BranchSpec:
    name: str
    children: tuple[str, ...]
    profile: core.Profile = core.Profile()


@dataclass(frozen=True)
class GraphSpec:
    terminals: tuple[str, ...]
    branches: tuple[BranchSpec, ...]
    root: str

    @property
    def edge_count(self):
        return sum(len(branch.children) for branch in self.branches)

    def validate(self):
        names = self.terminals + tuple(branch.name for branch in self.branches)
        if not 0 < len(names) <= 4096 or len(set(names)) != len(names):
            raise ValueError("one to 4096 distinct graph node names required")
        if not all(isinstance(name, str) and name for name in names) or self.root not in names:
            raise ValueError("nonempty node names and an existing root required")
        known = set(names)
        if self.edge_count > 131072:
            raise ValueError("edge bound exceeded")
        for branch in self.branches:
            branch.profile.validate()
            if not 0 < len(branch.children) <= 512 or any(child not in known for child in branch.children):
                raise ValueError("bounded branches must reference existing children")


@dataclass(frozen=True)
class BoundValue:
    value: float
    terminal_gradient: tuple[float, ...]
    edge_weight_gradient: tuple[float, ...]
    profile_gradient: Mapping[str, Mapping[str, float]]
    max_implicit_residual: float


def evaluate_outputs(spec, terminal_values, edge_weights):
    """Evaluate the exact saved DAG in the existing binary64 reference.

    Edge entries follow spec.branches order, then each branch's children order.
    They are normalized separately at each node by the original NDU operator.
    The returned derivative is with respect to the supplied weights, including
    normalization. In particular it can be chained through a floor-mixture
    probability law; it is not the softmax-logit derivative of that mixture.
    Reused DAG nodes accumulate every incoming adjoint. Unreachable inputs have
    zero gradient, but all supplied scalar domains are still checked.
    """
    spec.validate()
    values = tuple(float(value) for value in terminal_values)
    weights = tuple(float(weight) for weight in edge_weights)
    if len(values) != len(spec.terminals) or len(weights) != spec.edge_count:
        raise ValueError("terminal or flattened edge shape mismatch")
    if not all(isfinite(value) and 0 <= value <= 1 for value in values):
        raise ValueError("terminal utilities must be finite in [0,1]")
    if not all(isfinite(weight) and weight >= 0 for weight in weights):
        raise ValueError("edge weights must be finite and nonnegative")
    nodes = {name: core.Leaf(value) for name, value in zip(spec.terminals, values)}
    cursor = 0
    for branch in spec.branches:
        end = cursor + len(branch.children)
        local_weights = weights[cursor:end]
        if not any(weight > 0 for weight in local_weights):
            raise ValueError("each branch requires positive weight mass")
        nodes[branch.name] = core.Branch(branch.children, local_weights, branch.profile)
        cursor = end
    result = core.evaluate(nodes, spec.root)
    terminal_gradient = tuple(result.terminal_gradient.get(name, 0.0) for name in spec.terminals)
    edge_gradient = tuple(value for branch in spec.branches
                          for value in result.weight_gradient.get(branch.name, (0.0,) * len(branch.children)))
    return BoundValue(result.value, terminal_gradient, edge_gradient,
                      result.profile_gradient, result.max_implicit_residual)


def contract_shared_parameters(result, terminal_jacobian, edge_weight_jacobian):
    """Contract caller-supplied analytic Jacobian rows against the NDU adjoint.

    Every row refers to the same ordered parameter vector. A parameter reused
    in an encoder, transition, decoder or policy is consequently summed over
    all its uses. This reference contraction is intended for small diagnostics;
    an autodiff engine should use VJPs for large models instead of dense rows.
    """
    terminal = tuple(tuple(map(float, row)) for row in terminal_jacobian)
    weights = tuple(tuple(map(float, row)) for row in edge_weight_jacobian)
    if len(terminal) != len(result.terminal_gradient) or len(weights) != len(result.edge_weight_gradient):
        raise ValueError("Jacobian output rows do not match bound inputs")
    rows = terminal + weights
    width = len(rows[0]) if rows else 0
    if not all(len(row) == width and all(isfinite(value) for value in row) for row in rows):
        raise ValueError("finite Jacobian rows with a common parameter order required")
    from math import fsum
    multipliers = result.terminal_gradient + result.edge_weight_gradient
    if not all(isfinite(scale) for scale in multipliers):
        raise ArithmeticError("nonfinite output cotangent")
    contracted = []
    for column in range(width):
        terms = [scale * row[column] for scale, row in zip(multipliers, rows)]
        if not all(isfinite(term) for term in terms):
            raise ArithmeticError("shared-parameter product exceeds binary64 range")
        try:
            value = fsum(terms)
        except OverflowError as error:
            raise ArithmeticError("shared-parameter sum exceeds binary64 range") from error
        if not isfinite(value):
            raise ArithmeticError("nonfinite shared-parameter derivative")
        contracted.append(value)
    return tuple(contracted)


def make_torch_objective(spec):
    """Build an optional first-order PyTorch autograd operator.

    Both arguments must be one-dimensional float32 or float64 tensors with the
    same dtype and device. They must remain attached to the caller's shared
    graph. The forward numerical reference runs on CPU in binary64, and value
    and VJP are cast back to the input dtype/device. This is a correctness bridge,
    not a fused GPU kernel. Torch is imported only when this factory is called.
    """
    spec.validate()
    import torch
    from torch.autograd.function import once_differentiable

    class RecursiveNDU(torch.autograd.Function):
        @staticmethod
        def forward(ctx, terminal_values, edge_weights):
            if terminal_values.ndim != 1 or edge_weights.ndim != 1:
                raise ValueError("one-dimensional terminal and edge tensors required")
            if terminal_values.dtype not in (torch.float32, torch.float64):
                raise ValueError("float32 or float64 tensors required")
            if edge_weights.dtype != terminal_values.dtype or edge_weights.device != terminal_values.device:
                raise ValueError("terminal and edge dtype/device must agree")
            result = evaluate_outputs(
                spec,
                terminal_values.detach().to(device="cpu", dtype=torch.float64).tolist(),
                edge_weights.detach().to(device="cpu", dtype=torch.float64).tolist(),
            )
            maximum = torch.finfo(terminal_values.dtype).max
            coefficients = result.terminal_gradient + result.edge_weight_gradient
            if any(not isfinite(value) or abs(value) > maximum for value in coefficients):
                raise ArithmeticError("NDU VJP is not finite in the requested tensor dtype")
            terminal_gradient = terminal_values.new_tensor(result.terminal_gradient)
            edge_gradient = edge_weights.new_tensor(result.edge_weight_gradient)
            if not bool(torch.isfinite(terminal_gradient).all() and torch.isfinite(edge_gradient).all()):
                raise ArithmeticError("NDU VJP cast is nonfinite")
            ctx.save_for_backward(terminal_gradient, edge_gradient)
            return terminal_values.new_tensor(result.value)

        @staticmethod
        @once_differentiable
        def backward(ctx, output_gradient):
            terminal_gradient, edge_gradient = ctx.saved_tensors
            terminal = output_gradient * terminal_gradient
            weights = output_gradient * edge_gradient
            if not bool(torch.isfinite(terminal).all() and torch.isfinite(weights).all()):
                raise ArithmeticError("scaled NDU VJP is nonfinite")
            return terminal, weights

    return RecursiveNDU.apply
