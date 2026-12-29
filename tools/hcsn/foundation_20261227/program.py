"""Knowledge-to-weight compiler for a structured HCSN parameter-field stem.

The fields implement declared numerical primitives, not a pretrained semantic
encoder. Construction uses no labels, gradients, optimizer, random weights, or
model fitting. All vertices have support in the declared input domain.
"""

import hashlib
import json
import math
from pathlib import Path

import numpy as np

FAMILIES = ("PERC", "MEM", "PRED", "CTRL", "VERIFY", "ACT", "LEARN")
CHANNELS = (
    "drive", "boundary_logit", "belief_score", "innovation", "forecast",
    "running_utility", "uncertainty", "budget_gate", "continuation",
    "verify_margin", "learn_gate", "act_score", "communication", "abstain_score",
)
ROLE_FAMILY = {
    "Representation": "PERC", "MemoryRead": "MEM", "Predictor": "PRED",
    "Value": "CTRL", "Decision": "CTRL", "Planner": "CTRL", "Router": "CTRL",
    "Evaluator": "VERIFY", "ActionProposal": "ACT", "Plasticity": "LEARN",
    "Communication": "CTRL",
}
GRIDS = {
    "smoke": (5, 5, 5, 5),
    "0.1B": (32, 32, 32, 31),
    "0.5B": (48, 48, 48, 46),
    "1B": (57, 57, 57, 55),
}
# Explicit design constants, not measurements or fitted estimates.
GAIN = (0.35, 0.18, 0.55, 0.8, 0.25, 0.65, 0.3)
TONIC = (0.2, 0.35, 0.1, 0.05, 0.1, 0.15, 0.05)
COST = (0.05, 0.08, 0.12, 0.2, 0.25, 0.18, 0.1)
DISCOUNT = (0.12, 0.03, 0.08, 0.1, 0.2, 0.15, 0.06)
SHIFT = (-0.15, -0.3, 0.0, 0.1, 0.3, 0.15, -0.1)
MODEL_SCHEMA = "hepta.hcsn.structured-parameter-field-stem.v1"


def family_name(role):
    name = ROLE_FAMILY.get(role, role)
    if name not in FAMILIES:
        raise ValueError(f"unknown cell role or family: {role}")
    return name


def coordinates(values):
    """Input is (signal, target, uncertainty, budget), in the declared box."""
    a = np.asarray(values, dtype=np.float64)
    if a.shape[-1:] != (4,) or not np.all(np.isfinite(a)):
        raise ValueError("finite (...,4) coordinates required")
    if np.any(a[..., :2] < -1) or np.any(a[..., :2] > 1):
        raise ValueError("signal and target must be in [-1,1]")
    if np.any(a[..., 2:] < 0) or np.any(a[..., 2:] > 1):
        raise ValueError("uncertainty and budget must be in [0,1]")
    return a


def knowledge_field(role, values):
    """Declared primitives and explicit analytic no-table baseline.

    belief_score is a logistic score, not an empirically calibrated posterior.
    running_utility is a local quadratic design, not the complete global NDU.
    abstain_score and act_score are unnormalized scores, not probabilities.
    """
    index = FAMILIES.index(family_name(role))
    a = coordinates(values)
    x, y, u, b = np.moveaxis(a, -1, 0)
    error = y - x
    belief = 1 / (1 + np.exp(-(2*x + y)))
    utility = -(0.5 + COST[index])*error**2 - 0.1*u - 0.05*(1-b)
    gate = b/(0.25+b)*(1-0.5*u)
    return np.stack((
        GAIN[index]*error/(1+u) + TONIC[index]*x,
        1.5*(u-0.5) + 0.5*(1-b) - 0.25*y + SHIFT[index],
        belief, error, x + 0.25*(1-u)*error, utility, u, gate,
        np.exp(-DISCOUNT[index]*(1+0.5*u))*(1-0.25*error**2),
        (1-u)*b - 0.25*np.abs(error), u*b*(0.5+0.5*np.abs(error)),
        utility + b*belief - 0.15*u,
        np.tanh((1+0.1*index)*(x+y))*b,
        u + 0.5*(1-b) + 0.1*np.abs(error),
    ), axis=-1)


def specification(scale):
    if scale not in GRIDS:
        raise ValueError(f"unknown scale: {scale}")
    shape = GRIDS[scale]
    field_count = len(FAMILIES)*math.prod(shape)*len(CHANNELS)
    return dict(
        schema=MODEL_SCHEMA, label=scale, grid=list(shape),
        coordinate_order=["signal", "target", "uncertainty", "budget"],
        coordinate_bounds=[[-1, 1], [-1, 1], [0, 1], [0, 1]],
        channel_order=list(CHANNELS), families=list(FAMILIES), roles=ROLE_FAMILY,
        stored_parameter_count=field_count + 7*14*14 + 2 + 9,
        field_parameter_count=field_count, head_parameter_count=7*14*14,
        profile_parameter_count=2,
        rectifier_parameter_count=9,
        maximum_coefficients_read_per_single_family_event=64*14 + 14*14 + 2 + 9,
        interpolation="local cubic signal/target; physical-linear uncertainty/budget",
        budget_axis="square of a uniform [0,1] grid",
        crease_basis="two explicitly weighted ReLU units for abs(target-signal)",
        state_scalars_per_family=3,
        weight_origin="declared analytic rules evaluated at tensor-product lattice vertices",
        gradient_steps=0, optimizer_steps=0, labeled_fit_examples=0,
        generated_training_examples=0, random_weight_values=0,
        independent_semantic_knowledge_does_not_scale_with_lattice_size=True,
        dense_checkpoint_is_lossy_discretization_of_compact_rule_program=True,
        general_language_vision_audio_capability="not established",
        production_cell_owner_integration="not implemented by this research model",
        hcsn_profile="fixed-H moving endpoint implicit Euler; reset-corrected Risk field",
        reset_semantics="no hard reset event in the phase state",
    )


def tensor_specs(scale):
    from .artifacts import TensorSpec
    shape = GRIDS[scale] + (14,)
    specs = [TensorSpec(name=f"{role}_field", shape=shape, owner=i,
                        assignment=f"knowledge_field:{role}:v1")
             for i, role in enumerate(FAMILIES)]
    specs.extend([
        TensorSpec(name="role_heads", shape=(7, 14, 14), owner=0,
                   assignment="identity heads; later explicit protected edits"),
        TensorSpec(name="cell_profile", shape=(2,), owner=0,
                   assignment="dt=0.1; Risk weight=1.0; remaining physics fixed by runtime"),
        TensorSpec(name="crease_parameters", shape=(9,), owner=0,
                   assignment="two ReLU absolute-difference units plus exact field combination"),
    ])
    return specs


def fill_weights(spec, offset, count):
    """Streaming compilation with bounded temporary memory."""
    if spec.name == "role_heads":
        return np.broadcast_to(np.eye(14, dtype=np.float32), (7,14,14)).reshape(-1)[offset:offset+count].copy()
    if spec.name == "cell_profile":
        return np.array([0.1, 1.0], dtype=np.float32)[offset:offset+count]
    if spec.name == "crease_parameters":
        return np.array([-1,1,1,-1,1,1,-.25,1,.1],dtype=np.float32)[offset:offset+count]
    role = spec.name.removesuffix("_field")
    shape = tuple(spec.shape)
    result = np.empty(count, dtype=np.float32)
    begin = 0
    while begin < count:
        first = (offset+begin)//14
        skip = (offset+begin) % 14
        length = min(16384*14-skip, count-begin)
        vertices = (skip+length+13)//14
        vertex = np.arange(first, first+vertices, dtype=np.int64)
        multi = np.array(np.unravel_index(vertex, shape[:4])).T
        z = multi / (np.asarray(shape[:4])-1)
        z[:, :2] = 2*z[:, :2]-1
        z[:, 3] **= 2
        values = knowledge_field(role, z)
        # Compile smooth factors; the explicit ReLU network handles the crease.
        u,b = z[:,2],z[:,3]
        values[:,9] = (1-u)*b
        values[:,10] = .5*u*b
        values[:,13] = u+.5*(1-b)
        result[begin:begin+length] = values.reshape(-1)[skip:skip+length]
        begin += length
    return result


def source_identity():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def write_model(directory, scale, *, chunk_bytes=64 << 20):
    from .artifacts import write_checkpoint
    metadata = specification(scale)
    metadata["compiler_source_sha256"] = source_identity()
    return write_checkpoint(directory, tensor_specs(scale), fill_weights,
                            metadata=metadata, max_chunk_bytes=chunk_bytes)


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scale", choices=list(GRIDS), required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--chunk-mib", type=int, default=64)
    args = parser.parse_args()
    receipt = write_model(args.output, args.scale, chunk_bytes=args.chunk_mib << 20)
    print(json.dumps({"output":str(Path(args.output).resolve()),
                      "specification":specification(args.scale),
                      "manifest_schema":receipt.get("schema")}, indent=2))


if __name__ == "__main__":
    main()
