"""Exact source, data, profile, and preceding runtime qualification admission."""

import hashlib
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    state = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            state.update(block)
    return state.hexdigest()


def write(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def verify_source(root, manifest, expected=None):
    actual = sha(root / manifest)
    require(expected is None or actual == expected, "Source manifest differs")
    declared = read(root / manifest)["files"]
    paths = list(root.rglob("*"))
    require(not any(p.is_symlink() for p in paths)
            and {p.relative_to(root).as_posix() for p in paths if p.is_file()}
            == set(declared) | {manifest}, "Source contains extra, missing or aliased members")
    for name, digest in declared.items():
        require(sha(root / name) == digest, "Changed source member: " + name)
    return actual


def preceding_qualification(root, protocol, environment):
    names = ("RESULTS.json", "ADMISSION.json", "COMPONENTS.json", "KERNEL_V5_QUALIFICATION.json")
    result, admitted, component, kernel = [read(root / name) for name in names]
    require(result["status"] == "complete_fixed_parameter_qualification"
            and result["complete_student_paths"] == 195 and result["core_transitions"] == 585
            and result["media_files"] == 780 and result["gradient_vectors"] == 96
            and result["optimizer_updates"] == result["clipping_calls"] == 0,
            "The full preceding same-runtime numerical-v5 CV qualification is required")
    require(admitted["source_manifest_sha256"] == protocol["cv_source_manifest_sha256"]
            and admitted["parent_source_manifest_sha256"] == protocol["parent_source_manifest_sha256"]
            and admitted["environment"] == environment
            and result["model_unchanged_sha256"] == admitted["model_sha256"]
            and component["status"] == kernel["status"] == "passed"
            and result["kernel_profile"] == admitted["kernel_profile"] == kernel["kernel_profile"]
            == protocol["kernel_profile"]
            and result["core_profile"] == admitted["core_profile"] == protocol["core_profile"]
            and result["kernel_unit_qualification_sha256"] == admitted["kernel_qualification_sha256"]
            == sha(root / "KERNEL_V5_QUALIFICATION.json"), "Qualification source, environment or profile differs")
    return {name: sha(root / name) for name in names}


def inventory(root):
    files = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink() and (path.is_dir() or path.is_file()), "Aliased scientific output")
        if path.is_file():
            files[path.relative_to(root).as_posix()] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    write(root / "ALL_FILES.json", {"files": files, "file_count": len(files),
          "bytes_excluding_this_inventory": sum(v["bytes"] for v in files.values())})
