"""Verify frozen sources and the declared CPU environment before model imports."""
import hashlib
import importlib
import importlib.metadata
import json
from pathlib import Path
import re
import sys


def checked_json(path, expected):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Published descriptor hash differs: " + Path(path).name)
    return json.loads(raw)


def bootstrap(args):
    if sys.byteorder != "little":
        raise ValueError("This exact-word profile admits little-endian CPU hosts")
    if not re.fullmatch("[0-9a-f]{40}", args.freeze_commit):
        raise ValueError("Published source commit identity is required")
    root = Path(__file__).resolve().parent
    manifest = checked_json(root/"SOURCE_MANIFEST.json", args.source_manifest_sha256)
    for name, identity in manifest["files"].items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("Source-relative manifest entry")
        raw = (root/path).read_bytes()
        if {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} != identity:
            raise ValueError("Frozen study source changed: " + name)
    upstream = Path(args.upstream_root).resolve()
    pins = json.loads((root/"UPSTREAM_PINS.json").read_bytes())
    for name, identity in pins["files"].items():
        raw = (upstream/name).read_bytes()
        if {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} != identity:
            raise ValueError("Original dependency source changed: " + name)
    environment = checked_json(args.environment_lock, args.environment_lock_sha256)
    if set(environment) != {"python", "packages"} or set(environment["packages"]) != {"torch", "numpy", "scipy", "mpmath"}:
        raise ValueError("Complete externally frozen CPU environment descriptor")
    if sys.version.split()[0] != environment["python"] or {
            name: importlib.metadata.version(name) for name in environment["packages"]} != environment["packages"]:
        raise ValueError("Declared numerical environment changed")
    names = ("neural_media_codecs", "neural_media_model", "neural_media_tree", "carry_reference",
             "carry_torch", "stateful_phase_media", "stateful_actual", "source_loader")
    if any(name in sys.modules for name in names):
        raise ValueError("Fresh original scientific module namespace required")
    sys.path[:0] = [str(upstream), str(upstream/"phase")]
    modules = {name: importlib.import_module(name) for name in names}
    for name, module in modules.items():
        expected = upstream/("phase/source_loader.py" if name == "source_loader" else name+".py")
        if Path(module.__file__).resolve() != expected:
            raise ValueError("Original module origin differs")
    import torch
    actual_versions = {name: str(importlib.import_module(name).__version__)
                       for name in environment["packages"]}
    if actual_versions != environment["packages"]:
        raise ValueError("Imported numerical packages differ from frozen metadata")
    if (torch.get_default_device() != torch.device("cpu") or torch.get_default_dtype() != torch.float32
            or torch.cuda.is_initialized()):
        raise ValueError("Default CPU/F32 and no initialized CUDA execution required")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    reference = modules["source_loader"].load_reference(upstream/"reference")
    engine = modules["carry_reference"].CarryReference(reference)
    return engine, {"freeze_commit": args.freeze_commit, "source_manifest_sha256": args.source_manifest_sha256,
                   "environment_lock_sha256": args.environment_lock_sha256, "environment": environment,
                   "actual_imported_versions": actual_versions, "torch_cuda_build": torch.version.cuda,
                   "cuda_initialized_before": False, "cuda_availability_probed": False,
                   "cuda_compute_requested": False, "all_tensor_devices_required": "cpu",
                   "physical_profile": engine.profile, "physical_signature": repr(engine.signature),
                   "foundation_encoder_calls": 0, "all_private_inputs_remain_private": True}
