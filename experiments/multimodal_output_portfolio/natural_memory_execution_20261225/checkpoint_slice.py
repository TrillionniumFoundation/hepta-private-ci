"""Export one full checkpoint after verifying the complete prepare originals.

The private worker rechecks every exported original against the full manifest.
It does not claim to have re-read checkpoint or gradient files not transported.
"""
import json
from pathlib import Path
from execution_binding import (BINDINGS, NAMES, checked_json, complete_stage, identity,
                               relative, same_bindings, verify_files)


def validate_preparation(prepared, completed):
    if (prepared != completed or prepared.get("completed") is not True or prepared.get("phase") != "prepare"
            or prepared.get("candidate_order") != list(NAMES)
            or set(prepared.get("candidate_parameters", {})) != set(NAMES)
            or prepared.get("new_gradients") != 2 or prepared.get("new_proposals") != 6
            or prepared.get("anchor_unchanged") is not True
            or prepared.get("eval_access") != 0 or prepared.get("actual_trees") != 0):
        raise ValueError("Complete unchanged eight-candidate preparation required")
    if any(record.get("bytes") != 3309076 for record in prepared["candidate_parameters"].values()):
        raise ValueError("All candidates must retain the full 22-block extent")
    if prepared["candidate_parameters"][NAMES[0]] != prepared["candidate_parameters"][NAMES[1]]:
        raise ValueError("Both no-update controls must use identical complete anchor words")


def export(root, manifest_sha256, candidate, output):
    """Opaque byte copying and hashing only; no model import or media decoding."""
    if candidate not in NAMES:
        raise ValueError("Prospectively fixed candidate required")
    source, manifest, admission, completed = complete_stage(root, manifest_sha256)
    if admission.get("phase") != "prepare" or "PREPARATION.json" not in manifest["files"]:
        raise ValueError("Original preparation descriptor is not in the retained manifest")
    prepared = json.loads((source/"PREPARATION.json").read_bytes())
    validate_preparation(prepared, completed)
    stem = "anchor" if candidate in NAMES[:2] else candidate
    names = ("ADMISSION.json", "COMPLETE.json", "PREPARATION.json", "FILE_MANIFEST.json",
             f"checkpoints/{stem}.words", f"checkpoints/{stem}.json")
    if not set(names)-{"FILE_MANIFEST.json"} <= set(manifest["files"]):
        raise ValueError("Every transported predecessor record must be an original")
    destination = Path(output)
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    files = {}
    for name in names:
        raw = (source/name).read_bytes()
        path = destination/relative(name)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
        files[name] = identity(raw)
    result = {"schema": "natural-memory-complete-checkpoint-slice-v1", "candidate": candidate,
        "preparation_manifest_sha256": manifest_sha256, "files": files,
        "candidate_parameters": prepared["candidate_parameters"][candidate],
        "complete_parent_originals_verified_by_exporter": True,
        "complete_parent_files_verified": len(manifest["files"]),
        "transported_predecessor_files": len(names),
        "untransported_originals_remain_in_complete_parent_archive": True,
        "admission_bindings": {key: admission[key] for key in BINDINGS}}
    raw = (json.dumps(result, indent=2, sort_keys=True)+"\n").encode()
    with (destination/"SLICE.json").open("xb") as stream:
        stream.write(raw)
    return {"descriptor": identity(raw), "files": {**files, "SLICE.json": identity(raw)}}


def admit(root, descriptor_sha256, candidate, admission):
    root = Path(root).resolve()
    descriptor = checked_json(root/"SLICE.json", descriptor_sha256)
    if (descriptor["schema"] != "natural-memory-complete-checkpoint-slice-v1"
            or descriptor["candidate"] != candidate or candidate not in NAMES
            or descriptor["complete_parent_originals_verified_by_exporter"] is not True):
        raise ValueError("Explicit one-candidate slice identity required")
    verify_files(root, descriptor["files"])
    parent = checked_json(root/"FILE_MANIFEST.json", descriptor["preparation_manifest_sha256"])
    required = {"ADMISSION.json", "COMPLETE.json", "PREPARATION.json"}
    if not required <= set(parent["files"]) or "FAILURE.json" in parent["files"]:
        raise ValueError("The full parent manifest does not describe a complete preparation")
    for name, record in descriptor["files"].items():
        if name != "FILE_MANIFEST.json" and parent["files"].get(name) != record:
            raise ValueError("Transported bytes are not original predecessor bytes")
    prior = json.loads((root/"ADMISSION.json").read_bytes())
    if prior.get("phase") != "prepare":
        raise ValueError("The candidate predecessor must be the one prepare task")
    same_bindings(prior, admission)
    same_bindings(descriptor["admission_bindings"], admission)
    prepared = json.loads((root/"PREPARATION.json").read_bytes())
    validate_preparation(prepared, json.loads((root/"COMPLETE.json").read_bytes()))
    if descriptor["candidate_parameters"] != prepared["candidate_parameters"][candidate]:
        raise ValueError("Candidate identity differs from complete preparation")
    return root, prepared, descriptor
