"""Sparse, differentiable graph propagation for the finite-rollover wall response."""
import torch
from torch import nn


class BoundaryGraph(nn.Module):
    """Apply the local wall map to [..., states, features] or one [states] vector.

    initial_probability contains one positive coefficient per directed edge, including
    any required self edges. Its normalized rows give P and Q = gamma (P-I).
    edge_logit_offset may have shape [..., edges]. Conditional transition laws are
    held fixed within the horizon of each evaluation. Coefficients are made offline.
    """

    def __init__(self, states, sources, destinations, initial_probability, coefficients, static_gain):
        super().__init__()
        source = torch.as_tensor(sources, dtype=torch.long)
        dest = torch.as_tensor(destinations, dtype=torch.long)
        prob = torch.as_tensor(initial_probability, dtype=torch.float64)
        weights = torch.as_tensor(coefficients, dtype=torch.float64)
        if states < 1 or source.ndim != 1 or not (source.shape == dest.shape == prob.shape):
            raise ValueError("one source, destination and positive weight per edge required")
        if (
            source.numel() == 0 or source.min() < 0 or dest.min() < 0
            or source.max() >= states or dest.max() >= states
            or torch.unique(source * states + dest).numel() != source.numel()
            or torch.unique(source).numel() != states
        ):
            raise ValueError("invalid graph, duplicate edge or state without outgoing transition")
        if not torch.isfinite(prob).all() or not torch.all(prob > 0):
            raise ValueError("initial edge probabilities must be finite and positive")
        if (
            weights.ndim != 1 or not weights.numel() or not torch.isfinite(weights).all()
            or torch.any(weights < 0) or abs(weights.sum().item() - 1) > 1e-9
        ):
            raise ValueError("a positive-mass normalized kernel is required")
        if not (0 < static_gain < float("inf")):
            raise ValueError("invalid static gain")
        self.states = states
        self.static_gain = float(static_gain)
        self.register_buffer("source", source)
        self.register_buffer("destination", dest)
        self.register_buffer("weights", weights)
        self.edge_logits = nn.Parameter(prob.log())

    def forward(self, costs, edge_logit_offset=None):
        vector = costs.ndim == 1
        if vector:
            costs = costs.unsqueeze(-1)
        if costs.ndim < 2 or costs.shape[-2] != self.states:
            raise ValueError("expected a state vector or [..., states, features]")
        logits = self.edge_logits if edge_logit_offset is None else self.edge_logits + edge_logit_offset
        if logits.shape[-1] != self.source.numel():
            raise ValueError("one logit offset per edge required")
        if logits.is_complex() or costs.is_complex() or logits.device != costs.device:
            raise ValueError("costs and transition logits must be real and on the same device")
        dtype = torch.promote_types(costs.dtype, logits.dtype)
        batch = torch.broadcast_shapes(costs.shape[:-2], logits.shape[:-1])
        values = costs.to(dtype).expand(*batch, *costs.shape[-2:]).reshape(-1, self.states, costs.shape[-1])
        flat_logits = logits.to(dtype).expand(*batch, logits.shape[-1]).reshape(-1, logits.shape[-1])
        by_source = self.source.expand(flat_logits.shape[0], -1)
        maximum = flat_logits.new_full((flat_logits.shape[0], self.states), -torch.inf)
        maximum = maximum.scatter_reduce(1, by_source, flat_logits, reduce="amax", include_self=True)
        positive = (flat_logits - maximum.detach().gather(1, by_source)).exp()
        mass = torch.zeros_like(maximum).scatter_add(1, by_source, positive)
        probability = (positive / mass.gather(1, by_source)).unsqueeze(-1)
        # Horner's rule uses one message pass for each retained graph hop.
        result = self.weights[-1] * values
        for weight in self.weights[:-1].flip((0,)):
            messages = probability * result.index_select(1, self.destination)
            result = (weight * values).index_add(1, self.source, messages)
        result = (self.static_gain * result).reshape(*batch, *costs.shape[-2:])
        return result.squeeze(-1) if vector else result
