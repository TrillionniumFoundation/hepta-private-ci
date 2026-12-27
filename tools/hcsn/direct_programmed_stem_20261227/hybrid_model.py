"""Inference with frozen FFT branches and exact parent FP32 output matrices.

The factor artifact and CPU-authored parent remain immutable. This loader reads
the parent's existing out tensors; it never writes another weight artifact.
Importing this module does not import Torch or allocate GPU tensors.
"""
import hashlib
from pathlib import Path

from compile_weights import HERE, canonical, digest
from compile_structured import checked_parent_layout
from evaluate import read_manifest, read_tensor
from structured_model import load_structured


def registered_tensor_storage(model):
    """Count live registered tensors, deduplicating shared buffers and storage.

    These are tensor/storage bytes, not allocator peaks, activations, FFT
    workspaces, retained host arrays or total process/device memory.
    """
    groups = {}
    tensors, storages = {}, {}
    for kind, iterator in (("parameters", model.named_parameters()),
                           ("buffers", model.named_buffers())):
        count, elements, byte_count, by_dtype = 0, 0, 0, {}
        seen = set()
        for _, tensor in iterator:
            if id(tensor) in seen:
                continue
            seen.add(id(tensor))
            if tensor.is_meta:
                raise ValueError("Unmaterialized tensor in the executable model")
            size = tensor.numel() * tensor.element_size()
            count, elements, byte_count = count + 1, elements + tensor.numel(), byte_count + size
            dtype = str(tensor.dtype)
            row = by_dtype.setdefault(dtype, {"tensors": 0, "elements": 0, "bytes": 0})
            row["tensors"] += 1
            row["elements"] += tensor.numel()
            row["bytes"] += size
            tensors[id(tensor)] = size
            storage = tensor.untyped_storage()
            key = (str(tensor.device), storage.data_ptr(), storage.nbytes())
            storages[key] = storage.nbytes()
        groups[kind] = {"tensors": count, "elements": elements, "bytes": byte_count,
                        "by_dtype": by_dtype}
    return {**groups, "unique_registered_tensor_bytes": sum(tensors.values()),
            "unique_registered_storage_bytes": sum(storages.values()),
            "scope": "Registered executable tensors only; shared storage counted once; not peak memory."}


def load_hybrid(parent_directory, factor_directory, device="cpu"):
    """Return (model, unchanged_factor_manifest, hybrid_provenance).

    CPU-loaded parent out.weight/out.bias values replace only the inference
    modules. No optimizer, gradient computation, fitting or GPU weight update
    algorithm is used. Copying these immutable values to the inference device
    is ordinary model loading.
    """
    parent_root, parent = read_manifest(parent_directory)
    config, layout = checked_parent_layout(parent)
    model, factors = load_structured(factor_directory, device)
    parent_manifest_sha = digest(parent_root / "manifest.json")
    if (factors["parent_identity"] != parent["identity"]
            or factors["parent_manifest_sha256"] != parent_manifest_sha
            or canonical(factors["config"]) != canonical(parent["config"])):
        raise ValueError("Hybrid factor and dense parent identities/configurations differ")

    import torch
    from torch import nn

    out_inventory = []
    with torch.no_grad():
        for index, block in enumerate(model.blocks):
            module = nn.Linear(config.width, config.width, bias=config.bias,
                               device="meta", dtype=torch.float32)
            module.to_empty(device=device)
            for suffix, parameter in (("weight", module.weight), ("bias", module.bias)):
                name = f"blocks.{index}.out.{suffix}"
                row = layout[name]
                value = read_tensor(parent_root, row)
                if (tuple(value.shape) != tuple(parameter.shape) or value.size != row["elements"]
                        or row["dtype"] != "float32"
                        or (parent_root / row["path"]).stat().st_size != row["size_bytes"]):
                    raise ValueError("Exact parent out tensor layout/file size differs: " + name)
                parameter.copy_(torch.from_numpy(value))
                out_inventory.append({key: row[key] for key in
                                      ("name", "path", "shape", "dtype", "elements", "size_bytes", "sha256")})
            module.requires_grad_(False).eval()
            block.out = module
    model.requires_grad_(False).eval()
    extra_scalars = sum(row["elements"] for row in out_inventory)
    extra_file_bytes = sum(row["size_bytes"] for row in out_inventory)
    expected_extra = config.layers * (config.width * config.width + config.width)
    if len(out_inventory) != 2 * config.layers or extra_scalars != expected_extra:
        raise AssertionError("Hybrid out tensor inventory is incomplete")

    source_hashes = {name: digest(HERE / name) for name in
                     ("hybrid_model.py", "compile_structured.py", "structured_model.py", "evaluate.py")}
    binding = {"schema": "hepta.hcsn.fft-dense-out.identity.v1",
               "execution_mode": "fft_dense_out", "parent_identity": parent["identity"],
               "parent_manifest_sha256": parent_manifest_sha,
               "base_factor_identity": factors["identity"], "factor_sha256": factors["factor_sha256"],
               "config": factors["config"], "parent_out_tensors": out_inventory,
               "source_hashes": source_hashes, "upstream_source_hashes": factors["upstream_source_hashes"]}
    receipt = {
        "schema": "hepta.hcsn.fft-dense-out.execution.v1",
        "execution_mode": "fft_dense_out",
        "identity": hashlib.sha256(canonical(binding)).hexdigest(), "identity_binding": binding,
        "parent_directory": str(parent_root), "factor_directory": str(Path(factor_directory).resolve()),
        "base_factor_stored_float32_scalars": factors["stored_float32_scalars"],
        "base_factor_payload_bytes": factors["factor_payload_bytes"],
        "base_factor_file_bytes": factors["factor_file_bytes"],
        "extra_referenced_parent_out_tensor_count": len(out_inventory),
        "extra_referenced_parent_out_float32_scalars": extra_scalars,
        "extra_referenced_parent_out_payload_bytes": 4 * extra_scalars,
        "extra_referenced_parent_out_file_bytes": extra_file_bytes,
        "combined_referenced_float32_scalars": factors["stored_float32_scalars"] + extra_scalars,
        "combined_referenced_tensor_payload_bytes": factors["factor_payload_bytes"] + 4 * extra_scalars,
        "combined_referenced_tensor_file_bytes": factors["factor_file_bytes"] + extra_file_bytes,
        "unused_base_factor_arrays": ["out_gains"],
        "unused_base_factor_float32_scalars": config.layers,
        "active_registered_tensors": registered_tensor_storage(model),
        "storage_scope": "Existing factor NPZ plus referenced parent out NPY files; excludes manifests and other parent files.",
        "weight_file_digest_scope": "SHA-256 of complete referenced immutable parent NPY files.",
        "standalone_factor_artifact_sufficient": False, "parent_out_files_duplicated": False,
        "parent_artifact_mutated": False, "base_factor_artifact_mutated": False,
        "weight_origin": "Existing CPU-authored immutable FP32 parent tensors copied for inference.",
        "optimizer_steps": 0, "gpu_weight_optimization_steps": 0,
        "numerical_qualification_required": True, "general_foundation_capability": False,
    }
    return model, factors, receipt

