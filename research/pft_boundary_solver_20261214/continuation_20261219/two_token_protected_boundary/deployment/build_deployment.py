"""Freeze and package exact local sources; never deploy or execute a model."""
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
SOURCE, BUNDLE_ROOT = HERE.parent, HERE.parent.parent
TRANSFER = Path("/tmp/pft_53fa14228509_two_token_protected_boundary_deployment_v1")
AUDIT = Path("/workspace/scratch/53fa14228509/audit")
REMOTE = "/home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_new(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def source_entries():
    protocol = json.loads((SOURCE / "PROTOCOL.json").read_text())
    proposal_raw = (SOURCE / "PROPOSED_PROTOCOL.json").read_bytes()
    if sha(proposal_raw) != protocol["approved_plan_sha256"]:
        raise ValueError("registered proposal bytes differ")
    proposal = json.loads(proposal_raw)
    for key, value in proposal.items():
        if key not in {"schema", "status"} and protocol[key] != value:
            raise ValueError("registered scientific field changed: " + key)
    if sha((SOURCE / "THEORY_ZH.md").read_bytes()) != protocol["construction_proof_document_sha256"]:
        raise ValueError("registered theory bytes differ")
    for name, expected in protocol["original_helper_sha256"].items():
        if sha((BUNDLE_ROOT / name).read_bytes()) != expected:
            raise ValueError("original helper bytes differ: " + name)
    for name, expected in protocol["original_worker_sha256"].items():
        if sha((BUNDLE_ROOT / "calibration_forward/original_worker" / name).read_bytes()) != expected:
            raise ValueError("original worker bytes differ: " + name)
    parsed = ast.parse((SOURCE / "launch_protected.py").read_text())
    found = [ast.literal_eval(node.value) for node in parsed.body if isinstance(node, ast.Assign)
             and any(isinstance(target, ast.Name) and target.id == "SOURCE_NAMES" for target in node.targets)]
    if len(found) != 1 or len(found[0]) != 17 or len(set(found[0])) != 17:
        raise ValueError("exact seventeen-source set required")
    entries, pins = {}, {}
    for name in found[0]:
        path = SOURCE / name
        if any(item.is_symlink() for item in (path, *path.parents)):
            raise ValueError("source symlink rejected")
        target = path.resolve().relative_to(BUNDLE_ROOT).as_posix()
        if target in entries:
            raise ValueError("duplicate source bundle member")
        raw = path.read_bytes()
        if path.suffix == ".py":
            tree = ast.parse(raw, filename=str(path))
            if any(isinstance(node, ast.ImportFrom) and node.module == "__future__" for node in ast.walk(tree)):
                raise ValueError("repository prohibits __future__ imports")
        entries[target], pins[name] = raw, sha(raw)
    manifest = {"schema": "pft.two-token-protected-boundary.executable-source-freeze.v1",
        "status": "candidate-frozen-before-first-protected-two-token-execution", "files": dict(sorted(pins.items())),
        "approved_plan_sha256": protocol["approved_plan_sha256"],
        "construction_proof_document_sha256": protocol["construction_proof_document_sha256"],
        "installed_runtime_source_pins": protocol["installed_transformers_sources"],
        "scientific_execution_performed_by_builder": False}
    raw = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    with (SOURCE / "SOURCE_FREEZE.json").open("xb") as stream:
        stream.write(raw)
    entries["two_token_protected_boundary/SOURCE_FREEZE.json"] = raw
    return entries, sha(raw)


def zip_bytes(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in sorted(entries.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 19, 0, 0, 0))
            info.create_system, info.external_attr = 3, 0o100644 << 16
            archive.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    raw = buffer.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if len(archive.namelist()) != len(entries) or set(archive.namelist()) != set(entries):
            raise ValueError("ZIP member set differs")
        for name, expected in entries.items():
            if archive.read(name) != expected:
                raise ValueError("ZIP exact byte readback differs")
    return raw


def main():
    entries, freeze_sha = source_entries()
    archive = zip_bytes(entries)
    TRANSFER.mkdir(mode=0o700, exist_ok=False)
    name = "two_token_protected_boundary_bundle_v1.zip"
    for path in (TRANSFER / name, AUDIT / name):
        with path.open("xb") as stream:
            stream.write(archive)
    manifest = {"schema": "pft.two-token-protected-boundary.deployment.v1",
        "source_freeze_sha256": freeze_sha, "source_entries": 17, "archive_members": len(entries),
        "archive": {"name": name, "sha256": sha(archive), "bytes": len(archive)},
        "files": {key: {"sha256": sha(value), "bytes": len(value)} for key, value in sorted(entries.items())},
        "remote_bundle": REMOTE + "/two_token_protected_boundary_bundle_v1",
        "remote_output": REMOTE + "/two_token_protected_boundary_run_v1",
        "remote_supervision": REMOTE + "/two_token_protected_boundary_supervision_v1",
        "deployed": False, "scientific_experiment_executed": False}
    write_new(HERE / "DEPLOYMENT_MANIFEST.json", manifest)
    write_new(TRANSFER / "TRANSFER_PAYLOAD.json", {"manifest": manifest,
              "archive_base64": base64.b64encode(archive).decode("ascii")})
    print(json.dumps(manifest, sort_keys=True))


if __name__ == "__main__":
    main()
