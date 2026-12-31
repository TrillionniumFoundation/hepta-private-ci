"""Numeric binding of existing Dyadic results; no quantizer is called here."""

from dataclasses import dataclass
from fractions import Fraction

from dyadic_endpoint_v1.bounded import Work
from dyadic_endpoint_v1.contract import (
    EndpointGrid, QuantizedBridge, SourceBinding, WireIdentity, WorkSnapshot,
)
from joint_mass_trainable_critic_v1.contract import JointDirection

from .contract import MAX_OPERATIONS, CountEndpoint, FloorBinding, FloorRequest
from .core import _admit_request, _shape


@dataclass(frozen=True, slots=True)
class BoundFloorRequest:
    request: FloorRequest
    work: WorkSnapshot
    original_wire_bytes_verified: bool = False
    scope: str = "DYADIC_GRID_AND_BACKEND_NUMERIC_BINDING_ONLY"


def _scaled_fraction(value, quantum, work):
    work.require(type(value) is Fraction, "FLOOR_BACKEND_FRACTION")
    numerator, denominator = value.numerator, value.denominator
    work.require(type(numerator) is int and type(denominator) is int
                 and numerator.bit_length() <= 64 and 0 < denominator <= quantum,
                 "FLOOR_BACKEND_FRACTION_RANGE")
    factor, remainder = work.idivmod(quantum, denominator)
    work.require(remainder == 0, "FLOOR_BACKEND_GRID_DENOMINATOR")
    scaled = work.imul(numerator, factor)
    work.bound(scaled, 128)
    return scaled


def _pair(values, directions, old, new, quantum, r, work):
    _shape(values, len(old), work, "FLOOR_BACKEND_SHAPE")
    _shape(directions, len(old), work, "FLOOR_BACKEND_SHAPE")
    for value, direction, a, c in zip(values, directions, old, new):
        observed = _scaled_fraction(value, quantum, work)
        observed_direction = _scaled_fraction(direction, quantum, work)
        expected_direction = work.shift(work.isub(c, a), r)
        work.require(observed == a and observed_direction == expected_direction,
                     "FLOOR_BACKEND_ENDPOINT_MISMATCH")


def request_from_quantized_bridge(bridge: QuantizedBridge, *, deadline_ns: int,
                                 operation_limit: int = MAX_OPERATIONS) -> BoundFloorRequest:
    if type(operation_limit) is not int or not 1 <= operation_limit <= MAX_OPERATIONS:
        raise ValueError("operation_limit outside affine-floor bound")
    work = Work(deadline_ns, operation_limit)
    work.require(type(bridge) is QuantizedBridge, "FLOOR_BRIDGE_TYPE")
    work.require(type(bridge.base_grid) is EndpointGrid
                 and type(bridge.end_grid) is EndpointGrid, "FLOOR_GRID_TYPE")
    work.require(type(bridge.binding) is SourceBinding, "FLOOR_SOURCE_BINDING_TYPE")
    work.require(type(bridge.backend) is JointDirection, "FLOOR_BACKEND_TYPE")
    work.require(type(bridge.source_identity) is WireIdentity
                 and type(bridge.evidence_identity) is WireIdentity,
                 "FLOOR_BRIDGE_IDENTITY_REQUIRED")
    binding = bridge.binding
    spec = FloorRequest(
        outcome_ids=bridge.backend.outcome_ids,
        base=CountEndpoint(bridge.base_grid.belief, bridge.base_grid.kernel),
        end=CountEndpoint(bridge.end_grid.belief, bridge.end_grid.kernel),
        q=bridge.q, r=bridge.r,
        binding=FloorBinding(
            binding.innovation_id, binding.output_semantics_digest,
            binding.encoder_generations, binding.generator_generations,
            binding.emission_generations, binding.critic_generations,
            bridge.source_identity, bridge.evidence_identity,
        ),
    )
    n, _, quantum = _admit_request(spec, work)
    backend = bridge.backend
    radius = backend.feasible_radius
    work.require(type(radius) is Fraction, "FLOOR_BACKEND_RADIUS_TYPE")
    work.require(type(radius.numerator) is int and type(radius.denominator) is int
                 and radius.numerator == 1
                 and radius.denominator == work.shift(1, spec.r),
                 "FLOOR_BACKEND_RADIUS_MISMATCH")
    _pair(backend.belief, backend.belief_direction, spec.base.belief,
          spec.end.belief, quantum, spec.r, work)
    _shape(backend.kernel, n, work, "FLOOR_BACKEND_SHAPE")
    _shape(backend.kernel_direction, n, work, "FLOOR_BACKEND_SHAPE")
    for i in range(n):
        _shape(backend.kernel[i], n, work, "FLOOR_BACKEND_SHAPE")
        _shape(backend.kernel_direction[i], n, work, "FLOOR_BACKEND_SHAPE")
        for j in range(n):
            _pair(backend.kernel[i][j], backend.kernel_direction[i][j],
                  spec.base.kernel[i][j], spec.end.kernel[i][j], quantum, spec.r, work)
    work.require(type(bridge.execution_authority) is str
                 and bridge.execution_authority == "DENY_ALL", "FLOOR_UPSTREAM_AUTHORITY")
    result = BoundFloorRequest(spec, work.finish())
    work.clock()
    return result
