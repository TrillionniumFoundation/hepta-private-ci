"""Load verified direct-stem tensors into the exact frozen upstream consumer.

CPU assignment is mandatory. GPU transfer, when desired, is a later read-only
evaluation decision. No optimizer, gradients, sampling or forward is performed
by this loader. Meta-module constructors create shapes, not random weight values.
"""

from dataclasses import asdict
import hashlib
import math
from pathlib import Path

from ..foundation_20261227.artifacts import ArtifactError, CheckpointReader, read_manifest
from .program import (UPSTREAM, INTERPRETATION, METADATA_KEYS, LEGACY_METADATA_KEYS,
                      check_upstream_source,
                      compiler_source_hash, config_for, construction_contract, head_contract,
                      ideal_bounds, tensor_specs)
from .source_profiles import (
    CURRENT_PROFILE, check_common_config, checkpoint_profile,
    profile_definition_sha256, source_for,
)


def _validate_direct_manifest(manifest):
    metadata = manifest["metadata"]
    try:
        check_common_config()
        profile = checkpoint_profile(metadata, current_compiler_sha256=compiler_source_hash())
    except ValueError as error:
        raise ArtifactError(str(error)) from error
    keys = METADATA_KEYS if profile == CURRENT_PROFILE else LEGACY_METADATA_KEYS
    if set(metadata) != keys:
        raise ArtifactError("direct-stem metadata fields do not match their profile")
    config = config_for(metadata.get("preset"))
    if metadata.get("config") != asdict(config):
        raise ArtifactError("checkpoint config does not match fixed preset")
    if metadata.get("typed_contract") != head_contract():
        raise ArtifactError("checkpoint typed contract mismatch")
    if (metadata.get("construction") != construction_contract() or
            metadata.get("interpretation") != INTERPRETATION or
            metadata.get("ideal_bounds") != ideal_bounds(config)):
        raise ArtifactError("checkpoint analytic construction declaration mismatch")
    row_bounds = metadata["assigned_f32_rownorm_bound_before_execution_roundoff"]
    if (type(row_bounds) is not dict or
            set(row_bounds) != {"input_max_row_l1", "out_max_row_l1", "hidden_abs"} or
            any(type(x) not in (int, float) or not math.isfinite(x) or x < 0.
                for x in row_bounds.values()) or
            row_bounds["hidden_abs"] >= 8. or
            row_bounds["hidden_abs"] != row_bounds["input_max_row_l1"] +
                3.75 * math.sqrt(config.layers) * row_bounds["out_max_row_l1"]):
        raise ArtifactError("checkpoint declared matrix bound malformed")
    expected = {spec.name: spec for spec in tensor_specs(config)}
    tensors = {row["name"]: row for row in manifest["tensors"]}
    if set(tensors) != set(expected):
        raise ArtifactError("checkpoint parameter names do not match upstream")
    for name, spec in expected.items():
        row = tensors[name]
        if (row["shape"] != list(spec.shape) or row["numel"] != spec.numel or
                row["category"] != spec.category or row["dtype"] != "<f4" or
                row["owner"] != spec.owner or row["assignment"] != spec.assignment):
            raise ArtifactError("checkpoint parameter layout mismatch: " + name)
    counts = manifest["counts"]
    if counts["buffer_scalars"] != 0 or counts["parameter_scalars"] != sum(s.numel for s in expected.values()):
        raise ArtifactError("checkpoint count mismatch")

    return metadata, config, expected, profile


def _archive_report(directory, metadata, profile, *, payload_verified):
    return {
        "schema": "hepta.hcsn.direct-stem.archive-verification.v1",
        "checkpoint": str(Path(directory).resolve()),
        "manifest_sha256": hashlib.sha256((Path(directory) / "manifest.json").read_bytes()).hexdigest(),
        "checkpoint_schema": metadata["schema"], "source_profile_id": profile,
        "expected_upstream_source": source_for(profile),
        "compiler_source_sha256": metadata["compiler_source_sha256"],
        "manifest_layout_and_declarations_verified": True,
        "artifact_all_bytes_verified": payload_verified,
        "formula_recomputed": False, "model_forward_calls": 0,
        "torch_import_requested_by_this_api": False,
        "execution_admitted": False,
        "scope": "Archive integrity/declarations only; no numerical compatibility or execution authority.",
    }


def inspect_direct_stem_manifest(directory):
    """Check a real manifest without reading tensor payload or importing Torch."""
    metadata, _config, _expected, profile = _validate_direct_manifest(read_manifest(directory))
    return _archive_report(directory, metadata, profile, payload_verified=False)


def verify_direct_stem_archive(directory):
    """Verify historical or current archive bytes; never load a model."""
    with CheckpointReader(directory, cache_chunks=1, max_slice_scalars=1) as reader:
        metadata, _config, _expected, profile = _validate_direct_manifest(reader.manifest)
        return _archive_report(directory, metadata, profile, payload_verified=True)


def load_direct_stem(directory, *, copy_slice_scalars=1_048_576):
    """Return (fully assigned CPU HCSNStem, evidence report), never partial state."""
    if type(copy_slice_scalars) is not int or not 1 <= copy_slice_scalars <= 16_777_216:
        raise ValueError("copy_slice_scalars must be 1..16777216")
    source_hashes = check_upstream_source()
    with CheckpointReader(directory, cache_chunks=2,
                          max_slice_scalars=copy_slice_scalars) as reader:
        metadata, config, expected, profile = _validate_direct_manifest(reader.manifest)
        if profile != CURRENT_PROFILE:
            raise ArtifactError(
                "historical direct-stem archive is not admitted by the current numerical profile; "
                "use its exact frozen legacy bundle, or create a separately qualified V2 artifact")
        import torch
        from .upstream.model import HCSNStem

        counts = reader.manifest["counts"]
        rng_before = torch.random.get_rng_state().clone()
        model = HCSNStem(config, device="meta", dtype=torch.float32)
        model.requires_grad_(False)
        actual = dict(model.named_parameters())
        if set(actual) != set(expected) or list(model.named_buffers()):
            raise ArtifactError("actual upstream module layout differs")
        for name, parameter in actual.items():
            if tuple(parameter.shape) != expected[name].shape or parameter.device.type != "meta":
                raise ArtifactError("actual upstream meta parameter mismatch: " + name)
        if not torch.equal(rng_before, torch.random.get_rng_state()):
            raise RuntimeError("meta construction unexpectedly advanced CPU RNG")

        # to_empty only allocates CPU storage. No model escapes before every
        # element has been replaced by a verified checkpoint value.
        model.to_empty(device="cpu")
        assigned = 0
        with torch.inference_mode():
            for name, parameter in model.named_parameters():
                target = parameter.reshape(-1)
                for start in range(0, parameter.numel(), copy_slice_scalars):
                    count = min(copy_slice_scalars, parameter.numel() - start)
                    values = reader.read_slice(name, start, count)
                    target[start:start + count].copy_(torch.from_numpy(values))
                    assigned += count
        model.eval()
        model.requires_grad_(False)
        if assigned != counts["parameter_scalars"]:
            raise RuntimeError("incomplete parameter assignment")
        if not torch.equal(rng_before, torch.random.get_rng_state()):
            raise RuntimeError("CPU assignment unexpectedly advanced RNG")
        if any(p.device.type != "cpu" or p.dtype != torch.float32 or p.requires_grad
               for p in model.parameters()):
            raise RuntimeError("assigned model device/dtype/gradient contract failed")
        manifest_sha = hashlib.sha256((Path(directory) / "manifest.json").read_bytes()).hexdigest()
        report = {
            "schema": "hepta.hcsn.direct-stem.cpu-load-receipt.v2",
            "checkpoint": str(Path(directory).resolve()), "manifest_sha256": manifest_sha,
            "preset": metadata["preset"], "source": UPSTREAM,
            "checkpoint_schema": metadata["schema"], "source_profile_id": profile,
            "source_profile_sha256": profile_definition_sha256(),
            "historical_checkpoint_reinterpreted": False,
            "normalized_upstream_sha256": source_hashes,
            "compiler_source_sha256": metadata["compiler_source_sha256"],
            "consumer_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "torch_version": torch.__version__,
            "device": "cpu", "dtype": "float32", "counts": dict(counts),
            "parameter_tensors": len(actual), "assigned_scalars": assigned,
            "unassigned_parameters": 0, "buffers": 0, "gradients_enabled": False,
            "random_weight_values_created": False, "cpu_rng_unchanged": True,
            "all_parameter_names_and_shapes_match_upstream": True,
            "artifact_all_bytes_verified": True, "formula_recomputed_on_load": False,
            "provenance_limit": "Metadata/source checks are not authenticated proof of past CPU execution; "
                                "retain the separate construction process receipt.",
            "model_forward_calls": 0,
        }
    return model, report


def forward_checked(model, inputs, state=None, **kwargs):
    """Evaluate the explicit typed input domain; no implicit clamp or conversion."""
    import torch

    if not isinstance(inputs, torch.Tensor) or inputs.dtype != torch.float32:
        raise ValueError("input must be a Float32 Torch tensor")
    if inputs.ndim != 3 or inputs.shape[0] < 1 or inputs.shape[1] < 1 or inputs.shape[2] != 32:
        raise ValueError("input shape must be nonempty [batch,time,32]")
    if not bool(torch.isfinite(inputs).all()) or not bool((inputs.abs() <= 1.).all()):
        raise ValueError("input coordinates must be finite and in [-1,1]")
    parameter = next(model.parameters())
    if inputs.device != parameter.device:
        raise ValueError("input device must match the assigned model")
    if state is not None:
        if len(state) != model.config.layers:
            raise ValueError("one (b,ready) pair required per layer")
        for pair in state:
            if not isinstance(pair, (tuple, list)) or len(pair) != 2:
                raise ValueError("state must contain (b,ready) pairs")
            for value in pair:
                if (not isinstance(value, torch.Tensor) or
                        tuple(value.shape) != (inputs.shape[0], model.config.width) or
                        value.dtype != torch.float32 or value.device != inputs.device or
                        not bool(torch.isfinite(value).all()) or
                        not bool(((value >= 0.) & (value <= 1.)).all())):
                    raise ValueError("initial state must be Float32 [batch,width] in [0,1]")
    with torch.inference_mode():
        return model(inputs, state=state, **kwargs)
