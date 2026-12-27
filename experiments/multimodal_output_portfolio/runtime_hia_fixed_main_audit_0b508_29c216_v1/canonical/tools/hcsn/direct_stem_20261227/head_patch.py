"""Small CPU-only local research head transaction; no production admission."""
import json
import numpy as np
from .qualification_helpers import HERE, digest

SCHEMA = "hepta.hcsn.direct-stem.local-head-edit.v1"


def save_candidate(directory, head, candidate, parent_sha, sources):
    path = directory/"head_edit.npz"
    arrays = {name: candidate[name] for name in ("weight", "bias", "old_weight", "old_bias")}
    with path.open("xb") as stream:
        np.savez(stream, **arrays)
    manifest = dict(schema=SCHEMA, head=head, shape=list(arrays["weight"].shape),
                    dtype="float32", parent_manifest_sha256=parent_sha,
                    protocol_sha256=digest(HERE/"qualification_protocol.json"),
                    source_pins=sources, arrays_sha256=digest(path),
                    lifecycle="CPU finite-anchor research candidate; explicit rollback; no production admission")
    with (directory/"head_edit.json").open("x") as stream:
        json.dump(manifest, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return manifest


def _unique_pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate patch metadata key")
        result[key] = value
    return result


def install_cpu(model, directory, parent_sha, sources, rollback=False):
    import torch
    if any(p.device.type != "cpu" for p in model.parameters()):
        raise ValueError("patch and rollback assignment must occur on CPU")
    manifest = json.loads((directory/"head_edit.json").read_text(), object_pairs_hook=_unique_pairs)
    required = {"schema", "head", "shape", "dtype", "parent_manifest_sha256",
                "protocol_sha256", "source_pins", "arrays_sha256", "lifecycle"}
    if set(manifest) != required or manifest["schema"] != SCHEMA:
        raise ValueError("head patch schema")
    if (not isinstance(manifest["shape"], list) or
            any(type(value) is not int for value in manifest["shape"]) or
            manifest["lifecycle"] != "CPU finite-anchor research candidate; explicit rollback; no production admission"):
        raise ValueError("head patch shape/lifecycle metadata")
    if (manifest["parent_manifest_sha256"] != parent_sha or manifest["source_pins"] != sources
            or manifest["protocol_sha256"] != digest(HERE/"qualification_protocol.json")
            or manifest["arrays_sha256"] != digest(directory/"head_edit.npz")
            or manifest["dtype"] != "float32" or manifest["head"] not in model.heads):
        raise ValueError("head patch identity")
    head = model.heads[manifest["head"]]
    if manifest["shape"] != list(head.weight.shape):
        raise ValueError("head patch shape")
    with np.load(directory/"head_edit.npz", allow_pickle=False) as file:
        if set(file.files) != {"weight", "bias", "old_weight", "old_bias"}:
            raise ValueError("head patch array keys")
        data = {name: file[name].copy() for name in file.files}
    for name, value in data.items():
        shape = tuple(head.bias.shape) if name.endswith("bias") else tuple(head.weight.shape)
        if value.dtype != np.dtype("float32") or value.shape != shape or not np.isfinite(value).all():
            raise ValueError("head patch array contract")
    expected = "" if rollback else "old_"
    if (not np.array_equal(head.weight.detach().numpy(), data[expected+"weight"])
            or not np.array_equal(head.bias.detach().numpy(), data[expected+"bias"])):
        raise ValueError("head patch current generation differs")
    prefix = "old_" if rollback else ""
    with torch.no_grad():
        head.weight.copy_(torch.from_numpy(data[prefix+"weight"]))
        head.bias.copy_(torch.from_numpy(data[prefix+"bias"]))
    return dict(head=manifest["head"], rollback=rollback, assignment_device="cpu",
                bytes_exact=bool(np.array_equal(head.weight.detach().numpy(), data[prefix+"weight"])
                                 and np.array_equal(head.bias.detach().numpy(), data[prefix+"bias"])))

