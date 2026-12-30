"""Only actual, immutable prerequisite artifacts can arm the fixed qualification."""
import json
from pathlib import Path

from .native import NativeIdentity, NativeRunner, verify_evidence
from .qualification_common import checked_json, identity, sha

FUNCTIONAL_SOURCE_SHA = "1f5b0bc7635cbaa351f1bd936c489d1938aebf114d2917446dfeb2a68c6fb8c5"
FILE_KEYS = {"native_binary", "native_source_freeze", "native_qualification", "native_seal",
             "functional_source_freeze", "functional_qualification", "functional_run_receipt"}


def prerequisite_inputs(args, registry=None):
    document = checked_json(args.dependency_inputs, 65536)
    if identity(args.dependency_inputs)["sha256"] != args.dependency_inputs_sha256:
        raise ValueError("actual dependency manifest identity")
    if (set(document) != {"schema", "status", "native_identity", "files"}
            or document["schema"] != "hepta.four-ndu-actual-dependencies.v1"
            or document["status"] != "actual_dependencies_frozen"
            or set(document["files"]) != FILE_KEYS):
        raise ValueError("all seven original prerequisite artifacts must be frozen, not pending")
    observed, parsed = {}, {}
    for name, row in document["files"].items():
        if set(row) != {"path", "bytes", "sha256"}:
            raise ValueError("exact prerequisite file row")
        path = Path(row["path"])
        maximum = 32*1024**2 if name == "native_binary" else 2*1024**2
        if not path.is_absolute() or path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= maximum:
            raise ValueError("bounded original prerequisite regular file")
        content = path.read_bytes()
        actual = dict(bytes=len(content), sha256=sha(content))
        if actual != {k:row[k] for k in actual}:
            raise ValueError("actual prerequisite changed: " + name)
        observed[name] = actual
        if name != "native_binary":
            parsed[name] = json.loads(content)
    pin = NativeIdentity(**document["native_identity"])
    if observed["native_binary"] != dict(bytes=pin.binary_bytes, sha256=pin.binary_sha256):
        raise ValueError("actual native binary identity")
    paths = {"source_freeze":document["files"]["native_source_freeze"]["path"],
             "qualification":document["files"]["native_qualification"]["path"],
             "native_seal":document["files"]["native_seal"]["path"]}
    verify_evidence(pin, paths)
    report = parsed["functional_qualification"]
    if (observed["functional_source_freeze"]["sha256"] != FUNCTIONAL_SOURCE_SHA
            or report.get("schema") != "hepta.four-functional-joint-qualification.v1"
            or report.get("passed") is not True or report.get("source_freeze_sha256") != FUNCTIONAL_SOURCE_SHA
            or report.get("rejection_count") != 19 or report.get("full_physical_paths") != 3
            or report.get("parameters_unchanged") is not True or report.get("global_rng_unchanged") is not True
            or report.get("native_invocations") != 0 or report.get("training_updates") != 0):
        raise ValueError("actual four-modal functional qualification must pass unchanged")
    if registry is not None and (report["model_generation"] != registry.generation
                                or report["resource_digest"] != registry.resource_digest):
        raise ValueError("actual functional qualification belongs to another model composition")
    # The raw functional runtime receipt is pinned for independent transport review,
    # not inferred here from a provider-specific status key.
    return pin, paths, observed, document["files"]["native_binary"]["path"]


def fresh_runner(args, registry):
    pin, paths, observed, executable = prerequisite_inputs(args, registry)
    return pin, NativeRunner(executable, pin, paths), observed
