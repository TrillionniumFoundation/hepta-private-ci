"""FFT/low-rank inference for a separately qualified authored HCSN profile."""
import hashlib
import io
from pathlib import Path
import zipfile

import numpy as np

from compile_weights import HERE, canonical, digest
from compile_structured import (SCHEMA, SCOPE, SOURCE_NAMES, UPSTREAM_SOURCE_NAMES,
                                factor_inventory, validated_profile)
from config import parameter_manifest
from evaluate import checked_json


def load_structured(directory, device="cpu"):
    if device not in ("cpu", "cuda"):
        raise ValueError("Unknown execution device")
    root = Path(directory).resolve()
    manifest = checked_json(root / "manifest.json")
    fields = {"schema", "parent_identity", "parent_manifest_sha256", "parent_stored_parameters",
              "parent_tensor_payload_bytes", "config", "preset", "factor_path", "factor_sha256",
              "factor_file_bytes", "stored_float32_scalars", "factor_payload_bytes", "inventory",
              "verified_parent_tensor_count", "verified_every_dense_matrix_against_construction",
              "source_hashes", "upstream_source_hashes", "construction_device", "training_examples",
              "optimizer_steps", "gpu_weight_updates", "construction_seconds", "scope",
              "general_foundation_capability", "identity"}
    if set(manifest) != fields or manifest["schema"] != SCHEMA or manifest["factor_path"] != "factors.npz":
        raise ValueError("Unsupported structured profile")
    config = validated_profile(manifest["preset"], manifest["config"])
    inventory = factor_inventory(config)
    if canonical(manifest["inventory"]) != canonical(inventory):
        raise ValueError("Factor inventory must exactly match the executable profile")
    parent_layout = parameter_manifest(config)
    scalars = sum(int(np.prod(row["shape"])) for row in inventory.values())
    parent_scalars = sum(row["parameters"] for row in parent_layout)
    counts = {"stored_float32_scalars": scalars, "factor_payload_bytes": scalars * 4,
              "parent_stored_parameters": parent_scalars, "parent_tensor_payload_bytes": parent_scalars * 4,
              "verified_parent_tensor_count": len(parent_layout), "training_examples": 0,
              "optimizer_steps": 0, "gpu_weight_updates": 0}
    if any(type(manifest[name]) is not int or manifest[name] != value for name, value in counts.items()):
        raise ValueError("Structured parameter/payload/construction count differs")
    if (manifest["verified_every_dense_matrix_against_construction"] is not True
            or manifest["general_foundation_capability"] is not False
            or manifest["construction_device"] != "cpu" or manifest["scope"] != SCOPE
            or type(manifest["construction_seconds"]) not in (int, float)
            or not np.isfinite(manifest["construction_seconds"]) or manifest["construction_seconds"] < 0):
        raise ValueError("Unsupported structured construction declaration")
    for name in ("parent_identity", "parent_manifest_sha256", "factor_sha256"):
        value = manifest[name]
        if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("Invalid structured identity: " + name)
    if set(manifest["source_hashes"]) != SOURCE_NAMES:
        raise ValueError("Structured source inventory differs")
    for name, sha in manifest["source_hashes"].items():
        if digest(HERE / name) != sha:
            raise ValueError("Structured source identity differs: " + name)
    if set(manifest["upstream_source_hashes"]) != UPSTREAM_SOURCE_NAMES:
        raise ValueError("Upstream source inventory differs")
    for name, sha in manifest["upstream_source_hashes"].items():
        if digest(HERE.parent / name) != sha:
            raise ValueError("Upstream source identity differs: " + name)
    path = root / "factors.npz"
    if path.is_symlink() or not path.is_file():
        raise ValueError("Factor bundle must be a regular file")
    with path.open("rb") as stream:
        payload = stream.read(8 * 1024 * 1024 + 1)
    if len(payload) > 8 * 1024 * 1024 or hashlib.sha256(payload).hexdigest() != manifest["factor_sha256"]:
        raise ValueError("Factor bundle identity differs")
    if type(manifest["factor_file_bytes"]) is not int or manifest["factor_file_bytes"] != len(payload):
        raise ValueError("Factor file size differs")
    # Admit only the bounded uncompressed NPZ profile emitted by np.savez.
    with zipfile.ZipFile(io.BytesIO(payload)) as bundle:
        members = bundle.infolist()
        names = {name + ".npy" for name in inventory}
        if len(members) != len(names) or {item.filename for item in members} != names:
            raise ValueError("Duplicate or unexpected factor archive members")
        for item in members:
            row = inventory[item.filename[:-4]]
            expected_bytes = 4 * int(np.prod(row["shape"]))
            if item.compress_type != zipfile.ZIP_STORED or not expected_bytes < item.file_size <= expected_bytes + 1024:
                raise ValueError("Factor member exceeds its declared layout")
    with np.load(io.BytesIO(payload), allow_pickle=False) as archive:
        if len(archive.files) != len(inventory) or set(archive.files) != set(inventory):
            raise ValueError("Factor inventory differs")
        arrays = {name: archive[name] for name in archive.files}
    for name, value in arrays.items():
        row = inventory[name]
        if value.dtype != np.dtype("<f4") or list(value.shape) != row["shape"] or not np.isfinite(value).all():
            raise ValueError("Invalid factor tensor: " + name)
    if sum(value.size for value in arrays.values()) != scalars or sum(value.nbytes for value in arrays.values()) != scalars * 4:
        raise ValueError("Actual factor counts differ")

    import torch
    from torch import nn
    from model import HCSNStem

    if device == "cuda" and not torch.cuda.is_available():
        raise ValueError("Requested execution device is unavailable")

    def tensor(name):
        return torch.from_numpy(arrays[name]).to(device)

    semantic = tensor("input_projection.weight")
    rotation = torch.complex(tensor("rotation.real"), tensor("rotation.imag"))
    alternating = tensor("alternating_sign")

    class DCTLinear(nn.Module):
        def __init__(self, layer, site, amplitude, multiplier):
            super().__init__()
            self.amplitude = amplitude
            self.row_shift = multiplier * (layer + 1)
            self.column_shift = (multiplier + 2) * (layer + 1)
            self.sign = -1 if (layer + multiplier) % 2 else 1
            self.register_buffer("rotation", rotation)
            self.register_buffer("alternating", alternating)
            self.register_buffer("bias", tensor(f"blocks.{layer}.{site}.bias"))

        def forward(self, value):
            z = torch.roll(value * self.alternating * self.sign, self.column_shift, dims=-1)
            spectrum = z * self.rotation
            spectrum = torch.cat((spectrum, torch.zeros_like(spectrum[..., :1])), dim=-1)
            transformed = torch.fft.irfft(spectrum, n=2 * config.width, dim=-1)[..., :config.width]
            return self.amplitude * torch.roll(transformed, -self.row_shift, dims=-1) + self.bias

    class ProjectedLinear(nn.Module):
        def __init__(self, gain):
            super().__init__()
            self.gain = float(gain)
            self.register_buffer("semantic", semantic)

        def forward(self, value):
            return self.gain * (value - (value @ self.semantic) @ self.semantic.T)

    def small_linear(name, incoming, outgoing):
        module = nn.Linear(incoming, outgoing, bias=True, device="meta", dtype=torch.float32)
        module.to_empty(device=device)
        with torch.no_grad():
            module.weight.copy_(tensor(name + ".weight"))
            module.bias.copy_(tensor(name + ".bias"))
        return module

    model = HCSNStem(config, device="meta", dtype=torch.float32)
    model.input_projection = small_linear("input_projection", config.input_dim, config.width)
    model.heads["rules"] = small_linear("heads.rules", config.width, 12)
    for layer, block in enumerate(model.blocks):
        for site, amplitude, multiplier in (("drive", .35, 3), ("time", .125, 5), ("gate", .25, 7)):
            setattr(block, site, DCTLinear(layer, site, amplitude, multiplier))
        block.out = ProjectedLinear(arrays["out_gains"][layer])
    model.eval().requires_grad_(False)
    return model, manifest
