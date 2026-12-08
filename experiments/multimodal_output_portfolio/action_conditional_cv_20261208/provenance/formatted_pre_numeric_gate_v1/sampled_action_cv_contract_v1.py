"""Explicit source, runtime and weight-import contracts for the new study."""

import hashlib
import json
import platform
from pathlib import Path
import sys

import numpy as np
import PIL
import torch

from .model import tensor_digest
from .sampled_action_cv_execution_v1 import model_execution_snapshot
from .sampled_action_cv_model_v1 import ActionCvJointGeneratorV1
from .sampled_action_cv_plan_v1 import (
    HISTORICAL_REGISTRY,
    INHERITED_SOURCE,
    LOGMASS_KERNEL,
    LOGMASS_QUALIFICATION,
    LOGMASS_SOURCE,
    identity,
)
from .sampled_media_cv_training_registry_v5 import (
    load_model as load_historical_model,
    read_registry as read_historical_registry,
)
from .sampled_training_update_v3 import parameter_groups
from .sampled_branch_worker_v3 import load_sampled_ancestor


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pinned_json(path, expected):
    if type(expected) is not str or len(expected) != 64 or sha(path) != expected:
        raise ValueError("Pinned input file changed")
    return json.loads(Path(path).read_bytes())


def runtime_identity():
    return {
        "python": str(platform.python_version()),
        "python_implementation": str(platform.python_implementation()),
        "torch": str(torch.__version__),
        "numpy": str(np.__version__),
        "pillow": str(PIL.__version__),
        "platform": str(platform.platform()),
        "machine": str(platform.machine()),
        "byteorder": str(sys.byteorder),
        "device": "cpu",
        "model_precision": "float64",
        "default_dtype": str(torch.get_default_dtype()),
        "default_device": str(torch.get_default_device()),
        "torch_threads": torch.get_num_threads(),
        "torch_interop_threads": torch.get_num_interop_threads(),
        "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
        "matmul_precision": str(torch.get_float32_matmul_precision()),
        "cpu_capability": str(torch.backends.cpu.get_cpu_capability()),
        "torch_build_sha256": hashlib.sha256(
            torch.__config__.show().encode()
        ).hexdigest(),
    }


def configure_and_validate_runtime(numerical_qualification_path):
    """Admit one observed numeric runtime; later runs must also match new qual."""
    prior = pinned_json(numerical_qualification_path, LOGMASS_QUALIFICATION)
    if (
        prior.get("status") != "qualified_numerical_profile"
        or prior.get("qualified") is not True
        or prior.get("actual_population_complete") is not True
        or prior.get("source_manifest_sha256") != LOGMASS_SOURCE
    ):
        raise ValueError("The exact completed logmass qualification is required")
    torch.set_num_threads(1)
    if torch.get_num_interop_threads() != 1:
        torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    actual = runtime_identity()
    if actual != prior["environment"]:
        raise ValueError(
            "A changed numeric runtime requires a new explicit kernel/profile qualification"
        )
    if (
        actual["default_dtype"] != "torch.float32"
        or actual["default_device"] != "cpu"
        or actual["torch_threads"] != 1
        or actual["torch_interop_threads"] != 1
        or actual["deterministic_algorithms"] is not True
    ):
        raise ValueError("New execution departed from its registered numeric profile")
    return actual


def verify_source(path, expected):
    path = Path(path).resolve()
    manifest = pinned_json(path, expected)
    if manifest.get("schema") != "hepta.action-conditional-cv-source-manifest.v1":
        raise ValueError("Wrong action-CV source owner")
    root = path.parent
    for name, pin in manifest["files"].items():
        rel = Path(name)
        target = root / rel
        if (
            rel.is_absolute()
            or ".." in rel.parts
            or target.is_symlink()
            or not target.is_file()
            or sha(target) != pin
        ):
            raise ValueError("Declared source file path or bytes changed: " + name)
    actual = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
    if actual != set(manifest["files"]) | {path.name}:
        raise ValueError("Unregistered source extras or missing source files")
    inherited = pinned_json(root / "SOURCE_MANIFEST.json", INHERITED_SOURCE)
    for name, pin in inherited["files"].items():
        if sha(root / name) != pin:
            raise ValueError("Original d78 source was changed")
    kernel = (
        root
        / "experiments/multimodal_output_portfolio/joint_hepta_20261029/sampled_hepta_torch_logmass_v4.py"
    )
    if sha(kernel) != LOGMASS_KERNEL:
        raise ValueError("The exact qualified logmass implementation changed")
    return {
        "manifest_sha256": expected,
        "files": len(manifest["files"]),
        "inherited_files_byte_exact": len(inherited["files"]) + 1,
        "kernel_sha256": LOGMASS_KERNEL,
    }


def read_historical_inputs(path):
    # Old runtime is deliberately not imported as a current qualification.
    # The complete original 44-population, source and packet bindings remain.
    return read_historical_registry(
        path, HISTORICAL_REGISTRY, INHERITED_SOURCE, require_execution_runtime=False
    )


def import_parameter_state(old_model, *, provenance):
    """Only tensor weights migrate; model/core/execution identities are new."""
    config = old_model.config
    keys = (
        "width",
        "depth",
        "mode",
        "boundary",
        "observation",
        "controller_width",
        "matched_to",
        "token_limit",
    )
    if (
        config["width"] != 32
        or config["depth"] != 1
        or config["observation"] != "full_public"
        or config["token_limit"] != 16
    ):
        raise ValueError(
            "This paired study fixes the original full-public architecture"
        )
    before_rng = tensor_digest(torch.get_rng_state())
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(0)
        model = ActionCvJointGeneratorV1(**{key: config[key] for key in keys})
    groups = parameter_groups(model)
    model.load_state_dict(old_model.state_dict(), strict=True)
    model.eval()
    if (
        tensor_digest(model.state_dict()) != tensor_digest(old_model.state_dict())
        or tensor_digest(torch.get_rng_state()) != before_rng
        or {
            key: value
            for key, value in model.config.items()
            if key not in {"core_profile", "execution_profile"}
        }
        != {
            key: value
            for key, value in config.items()
            if key not in {"core_profile", "execution_profile"}
        }
    ):
        raise ValueError(
            "Explicit parameter import changed weights, RNG or architecture"
        )
    snapshot = model_execution_snapshot(model)
    receipt = {
        "schema": "hepta.action-cv-explicit-historical-weight-import.v1",
        "provenance": provenance,
        "original_model_config": config,
        "new_model_config": model.config,
        "model_sha256": tensor_digest(model.state_dict()),
        "new_execution_snapshot": snapshot,
        "new_execution_snapshot_sha256": identity(snapshot),
        "global_rng_unchanged": True,
        "historical_episode_or_execution_qualification_reused": False,
        "cross_runtime_execution_equivalence_claimed": False,
    }
    return model, groups, receipt


def import_historical_endpoint(registry_path, entry):
    if entry["kind"] not in {"initial", "media_cv_trained"}:
        raise ValueError(
            "Structural qualification cannot select other historical endpoints"
        )
    old, history = load_historical_model(registry_path, entry, INHERITED_SOURCE)
    if tensor_digest(old.state_dict()) != entry["model_sha256"]:
        raise ValueError("Historical endpoint tensor identity changed")
    return import_parameter_state(
        old,
        provenance={
            "registry_sha256": HISTORICAL_REGISTRY,
            "model_id": entry["model_id"],
            "packet_sha256": entry["packet_sha256"],
            "history": history,
        },
    )


def import_ancestor(root, entry):
    """Recreate the original fixed head initialization, then explicitly fork law."""
    before_rng = tensor_digest(torch.get_rng_state())
    old, imported = load_sampled_ancestor(root, entry)
    model, groups, receipt = import_parameter_state(
        old, provenance={"ancestor": imported}
    )
    if tensor_digest(torch.get_rng_state()) != before_rng:
        raise ValueError("Ancestor import consumed the caller's global RNG")
    return model, groups, receipt
