"""Synthetic nominal bridge inputs; no original quantizer or validator call."""
from dataclasses import replace
from fractions import Fraction
from hashlib import sha256

from dyadic_endpoint_v1.contract import (
    EndpointErrors, EndpointGrid, QuantizationBounds, QuantizedBridge, Ratio,
    SourceBinding, WireIdentity, WorkSnapshot,
)
from joint_mass_trainable_critic_v1.contract import JointDirection
from .q_contract import SYNTHETIC_EVIDENCE, SYNTHETIC_SOURCE

def _ratio(n, d=1):
    value = Fraction(n, d)
    return Ratio(value.numerator, value.denominator)

def _cube_map(cube, function):
    return tuple(tuple(tuple(function(x) for x in row) for row in matrix) for matrix in cube)

def _directions(old, new, q, r):
    return tuple(Fraction((c - a) * (1 << r), q) for a, c in zip(old, new))

def synthetic(spec):
    n, y, q = len(spec.base.belief), len(spec.outcome_ids), 1 << spec.q
    critics = tuple(tuple((-q,) * n for _ in range(n)) for _ in range(y))
    critic_values = _cube_map(critics, lambda a: Fraction(a, q))
    zeros = _cube_map(critics, lambda a: Fraction(0))
    base = EndpointGrid(spec.base.belief, spec.base.kernel, critics)
    end = EndpointGrid(spec.end.belief, spec.end.kernel, critics)
    kernel_values = _cube_map(base.kernel, lambda a: Fraction(a, q))
    kernel_directions = tuple(
        tuple(_directions(a, c, q, spec.r) for a, c in zip(old, new))
        for old, new in zip(base.kernel, end.kernel))
    backend = JointDirection(
        spec.outcome_ids, tuple(Fraction(a, q) for a in base.belief),
        kernel_values, _directions(base.belief, end.belief, q, spec.r),
        kernel_directions, critic_values, zeros, Fraction(1, 1 << spec.r))
    error = EndpointErrors(
        tuple(_ratio(0) for _ in range(n)),
        _cube_map(base.kernel, lambda a: _ratio(0)),
        _cube_map(critics, lambda a: _ratio(0)), _ratio(0),
        tuple(_ratio(0) for _ in range(n)), _ratio(0), (), ())
    bounds = QuantizationBounds(
        _ratio(n, q), _ratio(n * y, q), _ratio(2 * n * (1 << spec.r), q),
        _ratio(2 * n * y * (1 << spec.r), q), _ratio(1, 2 * q),
        _ratio(1 << spec.r, q))
    b = spec.binding
    binding = SourceBinding(b.innovation_id, b.output_semantics_digest,
                            b.encoder_generations, b.generator_generations,
                            b.emission_generations, b.critic_generations, None)
    source = WireIdentity(len(SYNTHETIC_SOURCE), sha256(SYNTHETIC_SOURCE).hexdigest())
    evidence = WireIdentity(len(SYNTHETIC_EVIDENCE), sha256(SYNTHETIC_EVIDENCE).hexdigest())
    # A declared synthetic zero-work field; it is never an actual execution receipt.
    work = WorkSnapshot(0, 0, (), 65536, 0, 0, False, 0)
    return QuantizedBridge(
        backend, base, end, error, error, bounds, spec.q, spec.r, binding,
        source, evidence, (SYNTHETIC_SOURCE,), (SYNTHETIC_EVIDENCE,), work)

def bridges(small, full):
    a, b = synthetic(small), synthetic(full)
    wrong_value = replace(a, backend=replace(a.backend, belief=(Fraction(1, 2),)))
    directions = (((Fraction(1, 4), Fraction(0)),),)
    wrong_direction = replace(a, backend=replace(a.backend, kernel_direction=directions))
    wrong_radius = replace(a, backend=replace(a.backend, feasible_radius=Fraction(1, 3)))
    nongrid = replace(a, backend=replace(a.backend, belief=(Fraction(1, 3),)))
    missing = replace(a, source_identity=None)
    return (a, b), (wrong_value, wrong_direction, wrong_radius, nongrid, missing)
