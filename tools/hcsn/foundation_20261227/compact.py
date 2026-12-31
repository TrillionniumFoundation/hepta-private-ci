"""Persisted compact weight program for the fourteen declared HCSN fields.

The operator graph is fixed code; every programmable family coefficient, shared
formula coefficient, ReLU coefficient, role head and cell profile value is read
from the verified checkpoint. No lattice, training data or gradient is required.
This is a typed numerical stem, not a general semantic foundation model.
"""

import hashlib
import json
import math
from pathlib import Path
from types import MappingProxyType

import numpy as np

from .artifacts import CheckpointReader, TensorSpec, write_checkpoint
from .hcsn_adapter import HCSNCell
from .model import StructuredStem
from .program import CHANNELS, FAMILIES, ROLE_FAMILY, coordinates, family_name


COMPACT_SCHEMA = "hepta.hcsn.compact-programmable-stem.v1"
FAMILY_COEFFICIENTS = ("gain", "tonic", "cost", "discount", "boundary_shift")
SHARED_COEFFICIENTS = (
    "unit", "drive_denominator_bias", "belief_signal_gain", "belief_target_gain",
    "boundary_uncertainty_gain", "boundary_uncertainty_center", "boundary_budget_gain",
    "boundary_target_gain", "forecast_gain", "utility_error_cost_offset",
    "utility_uncertainty_penalty", "utility_budget_penalty", "budget_gate_offset",
    "budget_gate_uncertainty", "continuation_uncertainty", "continuation_error_penalty",
    "learn_product_gain", "action_uncertainty_penalty", "communication_role_gain",
    "abstain_budget_gain")


def compact_tensor_specs():
    return [
        TensorSpec("family_coefficients", (7, 5), assignment="explicit role constants: gain, tonic, cost, discount, shift"),
        TensorSpec("shared_coefficients", (20,), assignment="explicit coefficients of the declared operator graph"),
        TensorSpec("crease_parameters", (9,), assignment="explicit two-ReLU absolute-innovation circuit and output coupling"),
        TensorSpec("role_heads", (7, 14, 14), assignment="identity heads; later explicit protected edits"),
        TensorSpec("cell_profile", (2,), assignment="dt=0.1 and Risk weight=1.0; other physics fixed by runtime"),
    ]


def compact_specification():
    return dict(
        schema=COMPACT_SCHEMA, label="compact",
        coordinate_order=["signal", "target", "uncertainty", "budget"],
        coordinate_bounds=[[-1, 1], [-1, 1], [0, 1], [0, 1]],
        channel_order=list(CHANNELS), families=list(FAMILIES), roles=ROLE_FAMILY,
        family_coefficient_order=list(FAMILY_COEFFICIENTS),
        shared_coefficient_order=list(SHARED_COEFFICIENTS),
        stored_parameter_count=sum(spec.numel for spec in compact_tensor_specs()),
        family_parameter_count=35, shared_parameter_count=20,
        crease_parameter_count=9, head_parameter_count=1372, profile_parameter_count=2,
        maximum_stored_coefficients_used_per_family_event=5 + 20 + 9 + 14 * 14 + 2,
        state_scalars_per_family=3,
        operator_graph="fixed declared arithmetic, sigmoid, exp, tanh, two ReLU units and HCSN dynamics",
        parameter_origin="explicit numeric rule coefficients, no label fitting or optimization by this writer",
        gradient_steps=0, optimizer_steps=0, generated_training_examples=0,
        raw_semantic_input_encoder="not implemented",
        general_language_vision_audio_capability="not established",
        production_cell_owner_integration="not established by this artifact",
        hcsn_profile="fixed-H moving endpoint implicit Euler; reset-corrected Risk field",
        reset_semantics="no hard reset event in the phase state")


def direct_assignments():
    """The programmer's complete numeric weight assignment, before serialization."""
    return dict(
        family_coefficients=np.array([
            [.35, .2, .05, .12, -.15],
            [.18, .35, .08, .03, -.3],
            [.55, .1, .12, .08, 0],
            [.8, .05, .2, .1, .1],
            [.25, .1, .25, .2, .3],
            [.65, .15, .18, .15, .15],
            [.3, .05, .1, .06, -.1]], dtype=np.float32),
        shared_coefficients=np.array([
            1, 1, 2, 1, 1.5, .5, .5, -.25, .25, .5,
            .1, .05, .25, .5, .5, .25, .5, .15, .1, .5], dtype=np.float32),
        crease_parameters=np.array([-1, 1, 1, -1, 1, 1, -.25, 1, .1], dtype=np.float32),
        role_heads=np.broadcast_to(np.eye(14, dtype=np.float32), (7, 14, 14)).copy(),
        cell_profile=np.array([.1, 1], dtype=np.float32))


def write_compact_model(directory, *, explicit_overrides=None, chunk_bytes=1 << 20):
    """Write a fresh immutable artifact; optional overrides are explicit numbers.

    The writer neither estimates nor fits override values. Their names are
    recorded in metadata so a caller assignment is not hidden as a default.
    """
    assignments = direct_assignments()
    overrides = {} if explicit_overrides is None else dict(explicit_overrides)
    if not set(overrides).issubset(assignments):
        raise ValueError("unknown compact weight tensor")
    for name, supplied in overrides.items():
        value = np.asarray(supplied, dtype=np.float32)
        if value.shape != assignments[name].shape or not np.all(np.isfinite(value)):
            raise ValueError("finite compact coefficient tensor with declared shape required")
        assignments[name] = value.copy()
    metadata = compact_specification()
    metadata["explicit_override_tensors"] = sorted(overrides)
    metadata["compiler_source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()

    def fill(spec, offset, count):
        return assignments[spec.name].reshape(-1)[offset:offset + count].copy()

    return write_checkpoint(directory, compact_tensor_specs(), fill,
                            metadata=metadata, max_chunk_bytes=chunk_bytes)


class CompactProgrammableStem(StructuredStem):
    """Same explicit-state/head-edit interface using 1,438 persisted coefficients.

    The inherited step and snapshot methods use the actual repository HCSN
    solver. The field implementation never calls the declarative reference.
    """

    def __init__(self, directory):
        self.directory = Path(directory).resolve()
        self.reader = CheckpointReader(self.directory, cache_chunks=4)
        try:
            self.metadata = self.reader.manifest["metadata"]
            expected = compact_specification()
            extra = {"explicit_override_tensors", "compiler_source_sha256"}
            if set(self.metadata) != set(expected) | extra:
                raise ValueError("compact model metadata fields differ from the schema")
            for key, value in expected.items():
                if (json.dumps(self.metadata[key], sort_keys=True, allow_nan=False)
                        != json.dumps(value, sort_keys=True, allow_nan=False)):
                    raise ValueError(f"compact model specification mismatch: {key}")
            source_hash = self.metadata["compiler_source_sha256"]
            if (not isinstance(source_hash, str) or len(source_hash) != 64
                    or any(char not in "0123456789abcdef" for char in source_hash)):
                raise ValueError("invalid compact source identity")
            if source_hash != hashlib.sha256(Path(__file__).read_bytes()).hexdigest():
                raise ValueError("compact compiler source differs from the loaded program")
            specs = {spec.name: spec for spec in compact_tensor_specs()}
            override_names = self.metadata["explicit_override_tensors"]
            if (not isinstance(override_names, list)
                    or any(not isinstance(name, str) for name in override_names)
                    or override_names != sorted(set(override_names))
                    or not set(override_names).issubset(specs)):
                raise ValueError("invalid explicit compact assignment inventory")
            if set(self.reader.tensors) != set(specs):
                raise ValueError("unconsumed or missing compact tensors")
            for name, spec in specs.items():
                tensor = self.reader.tensors[name]
                if (tuple(tensor["shape"]) != spec.shape or tensor["owner"] != spec.owner
                        or tensor["category"] != spec.category or tensor["assignment"] != spec.assignment):
                    raise ValueError("compact tensor layout or ownership mismatch")
            if self.reader.manifest["counts"]["parameter_scalars"] != expected["stored_parameter_count"]:
                raise ValueError("compact stored parameter count mismatch")
            self.family_coefficients = self.reader.read_slice("family_coefficients", 0, 35).reshape(7, 5)
            self.shared_coefficients = self.reader.read_slice("shared_coefficients", 0, 20)
            self.crease = self.reader.read_slice("crease_parameters", 0, 9).astype(np.float64)
            self.heads = self.reader.read_slice("role_heads", 0, 1372).reshape(7, 14, 14)
            profile = self.reader.read_slice("cell_profile", 0, 2)
            self.shared = MappingProxyType(dict(zip(SHARED_COEFFICIENTS,
                                                    map(float, self.shared_coefficients))))
            if (self.shared["drive_denominator_bias"] <= 0
                    or self.shared["budget_gate_offset"] <= 0
                    or self.shared["unit"] <= 0):
                raise ValueError("positive unit and denominator offsets required")
            for array in (self.family_coefficients, self.shared_coefficients, self.crease):
                array.flags.writeable = False
            self.cell = HCSNCell(dt=float(profile[0]), risk_weight=float(profile[1]))
            self.base_digest = hashlib.sha256((self.directory / "manifest.json").read_bytes()).hexdigest()
            self.generation = 0
        except Exception:
            self.reader.close()
            raise

    def field(self, role, values):
        role = family_name(role)
        index = FAMILIES.index(role)
        array = coordinates(values)
        if array.shape != (4,):
            raise ValueError("field evaluates one typed event at a time")
        x, target, u, budget = map(float, array)
        gain, tonic, cost, discount, shift = map(float, self.family_coefficients[index])
        s = self.shared
        one = s["unit"]
        error = target - x
        remaining = one - budget
        belief_logit = s["belief_signal_gain"] * x + s["belief_target_gain"] * target
        if belief_logit >= 0:
            belief = one / (one + one * math.exp(-belief_logit))
        else:
            exponential = math.exp(belief_logit)
            belief = one * exponential / (one + one * exponential)
        utility = (-(s["utility_error_cost_offset"] + cost) * error * error
                   - s["utility_uncertainty_penalty"] * u
                   - s["utility_budget_penalty"] * remaining)
        output = np.array([
            gain * error / (s["drive_denominator_bias"] + u) + tonic * x,
            s["boundary_uncertainty_gain"] * (u - s["boundary_uncertainty_center"])
            + s["boundary_budget_gain"] * remaining + s["boundary_target_gain"] * target + shift,
            belief, error, x + s["forecast_gain"] * (one - u) * error, utility, u,
            budget / (s["budget_gate_offset"] + budget) * (one - s["budget_gate_uncertainty"] * u),
            math.exp(-discount * (one + s["continuation_uncertainty"] * u))
            * (one - s["continuation_error_penalty"] * error * error),
            (one - u) * budget,
            s["learn_product_gain"] * u * budget,
            utility + budget * belief - s["action_uncertainty_penalty"] * u,
            math.tanh((one + s["communication_role_gain"] * index) * (x + target)) * budget,
            u + s["abstain_budget_gain"] * remaining], dtype=np.float64)
        c = self.crease
        absolute = c[4] * max(c[0] * x + c[1] * target, 0) + c[5] * max(c[2] * x + c[3] * target, 0)
        output[9] += c[6] * absolute
        output[10] *= c[7] + absolute
        output[13] += c[8] * absolute
        result = self.heads[index].astype(np.float64) @ output
        if not np.all(np.isfinite(result)):
            raise ArithmeticError("nonfinite compact parameter-field output")
        return result


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    manifest = write_compact_model(args.output)
    print(json.dumps(dict(output=str(Path(args.output).resolve()),
                          counts=manifest["counts"], specification=manifest["metadata"]),
                     sort_keys=True))


if __name__ == "__main__":
    main()
