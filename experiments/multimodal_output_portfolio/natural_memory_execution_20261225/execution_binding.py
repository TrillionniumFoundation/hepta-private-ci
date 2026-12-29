"""Bind bounded execution to the unchanged, already published scientific core."""
import hashlib
import importlib
import json
from pathlib import Path
import re
import sys

CORE_COMMIT = "a20f39b0358bfd516f9cd217b08cdde7f583448b"
CORE_MANIFEST = "23328a5c4d5feb460cc2e21a4bd338cd9dcb16f82033e935092ced817d84e526"
PROFILE = "private-ml-cpu600-as16g-art96m-v1"
NAMES = ("legacy_anchor", "memory_anchor", "pooled_step_1_8", "pooled_step_1_32",
         "pooled_step_1_128", "conditional_step_1_8", "conditional_step_1_32", "conditional_step_1_128")
MAX_FILE, MAX_INPUT, MAX_FILES = 4 << 20, 8 << 20, 16
BINDINGS = ("freeze_commit", "source_manifest_sha256", "environment_lock_sha256", "environment",
            "physical_profile", "physical_signature", "execution_freeze_commit", "execution_manifest_sha256")


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def relative(name):
    path = Path(name)
    if not name or path.is_absolute() or ".." in path.parts or str(path) != name:
        raise ValueError("Canonical relative artifact name required")
    return path


def checked_json(path, digest):
    raw = Path(path).read_bytes()
    if not re.fullmatch("[0-9a-f]{64}", digest) or identity(raw)["sha256"] != digest:
        raise ValueError("Explicit descriptor identity differs")
    return json.loads(raw)


def verify_files(root, records):
    root = Path(root).resolve()
    for name, expected in records.items():
        path = root/relative(name)
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
            raise ValueError("Regular retained artifact within its declared root required")
        if identity(path.read_bytes()) != expected:
            raise ValueError("Retained artifact words differ: " + name)


def complete_stage(root, manifest_sha256):
    """Collector-side full verification, including every original payload byte."""
    root = Path(root).resolve()
    manifest = checked_json(root/"FILE_MANIFEST.json", manifest_sha256)
    verify_files(root, manifest["files"])
    required = {"ADMISSION.json", "COMPLETE.json"}
    if not required <= set(manifest["files"]) or "FAILURE.json" in manifest["files"]:
        raise ValueError("Only a complete, failure-free retained stage is admissible")
    admission = json.loads((root/"ADMISSION.json").read_bytes())
    complete = json.loads((root/"COMPLETE.json").read_bytes())
    if complete.get("completed") is not True:
        raise ValueError("The predecessor did not complete")
    return root, manifest, admission, complete


def same_bindings(left, right):
    if any(left[key] != right[key] for key in BINDINGS):
        raise ValueError("Scientific source, execution source, environment or physical identity changed")


def install_core(core_root):
    root = Path(core_root).resolve()
    manifest = checked_json(root/"SOURCE_MANIFEST.json", CORE_MANIFEST)
    verify_files(root, manifest["files"])
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    return root


def verify_execution(args):
    here = Path(__file__).resolve().parent
    own = checked_json(here/"SOURCE_MANIFEST.json", args.execution_manifest_sha256)
    verify_files(here, own["files"])
    if not re.fullmatch("[0-9a-f]{40}", args.execution_freeze_commit):
        raise ValueError("Published execution source commit required")
    return own


def bootstrap(args):
    verify_execution(args)
    core = install_core(args.core_root)
    module = importlib.import_module("memory_bootstrap")
    if Path(module.__file__).resolve() != core/"memory_bootstrap.py":
        raise ValueError("Conflicting scientific bootstrap module")
    args.freeze_commit, args.source_manifest_sha256 = CORE_COMMIT, CORE_MANIFEST
    engine, admission = module.bootstrap(args)
    admission.update(execution_freeze_commit=args.execution_freeze_commit,
                     execution_manifest_sha256=args.execution_manifest_sha256,
                     private_resource_profile=PROFILE,
                     scientific_cohort_changed=False)
    return engine, admission


def admit_time(args, admission, role):
    record = checked_json(args.time_admission, args.time_admission_sha256)
    for key in ("freeze_commit", "source_manifest_sha256", "environment_lock_sha256",
                "execution_freeze_commit", "execution_manifest_sha256"):
        if record[key] != admission[key]:
            raise ValueError("Timing qualification source/environment differs")
    if (record["schema"] != "natural-memory-candidate-time-admission-v1"
            or record["estimated_seconds"][role] > 500 or record["all_roles_admitted"] is not True):
        raise ValueError("This finite task lacks its prospective time admission")
    return record
