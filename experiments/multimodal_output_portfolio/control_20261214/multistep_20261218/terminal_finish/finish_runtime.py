"""Frozen-byte admission and exact existing CPU decoder environment."""
import gc
import hashlib
import importlib.metadata
import json
from pathlib import Path
import sys


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while block := handle.read(1048576):
            h.update(block)
    return h.hexdigest()


def checked(path, expected):
    if sha(path) != expected:
        raise AssertionError("Frozen byte identity differs: " + str(path))


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def prepare(asset, prefix, here):
    protocol = read_json(here / "PROTOCOL.json")
    for name, expected in protocol["source_git_blobs"].items():
        data = (here / name).read_bytes()
        actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if actual != expected:
            raise AssertionError("New source Git blob differs: " + name)
    pp_path = prefix / "sources/PROTOCOL.json"
    checked(pp_path, protocol["prefix_protocol_sha256"])
    pp = read_json(pp_path)
    for name, expected in pp["new_sources"].items():
        checked(prefix / "sources" / name, expected)
    for name, expected in pp["cached_sources"].items():
        checked(asset / name, expected)
    admission_path = asset / pp["original_admission_relative_path"]
    checked(admission_path, pp["original_admission_sha256"])
    admission = read_json(admission_path)
    if sys.platform != "linux" or Path(sys.prefix).resolve() != (asset / "venv").resolve():
        raise AssertionError("Pinned existing Linux venv required")
    versions = {name: importlib.metadata.version(name) for name in pp["packages"]}
    if versions != pp["packages"] or versions != admission["package_versions"]:
        raise AssertionError("Exact original dependency versions required")
    original = Path(admission["scientific_output"])
    for name, expected in pp["original_files"].items():
        checked(original / name, expected)
    for name, expected in protocol["prefix_files"].items():
        checked(prefix / name, expected)
    prefix_result = read_json(prefix / "results/RESULT.json")
    if not prefix_result["complete"] or prefix_result["failures"]:
        raise AssertionError("Complete fixed-grid prefix required")

    import numpy as np
    import torch
    sys.path.insert(0, str(asset / "sources"))
    sys.path.insert(0, str(prefix / "sources"))
    import quality_components as Q
    import quality_precision as P
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_grad_enabled(False)
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    precision = P.configure(torch, "cpu_reference")
    if precision != admission["precision_profile"] or admission["route"] != "cpu_reference":
        raise AssertionError("Exact CPU precision profile required")
    arrays = {}
    for name in ("inputs", "noises", "outputs"):
        with np.load(original / (name + ".npz"), allow_pickle=False) as archive:
            arrays[name] = {key: archive[key].copy() for key in archive.files}
    models, space, definition = Q.load_muni(admission["paths"], torch.device("cpu"))
    model = models["image_decoder_net"]
    del models
    gc.collect()
    hashes = Q.module_hashes(model)
    previous = read_json(prefix / "results/MODEL_BINDING.json")
    if len(hashes) != 75 or hashes != previous["before"] or hashes != previous["after"]:
        raise AssertionError("Exact 75 frozen decoder tensors required")
    for key in ("definition_ast_sha256", "sampler_ast_sha256"):
        if definition[key] != previous["definition"][key]:
            raise AssertionError("Exact model and sampler definitions required")
    return {"protocol": protocol, "prefix_protocol": pp, "original": original,
            "arrays": arrays, "model": model, "space": space, "binding": previous["binding"],
            "hashes": hashes, "definition": definition, "precision": precision,
            "versions": versions, "Q": Q, "P": P, "torch": torch, "np": np,
            "prefix_result": prefix_result}
