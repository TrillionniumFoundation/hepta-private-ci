"""Bounded I/O recovery controller; preserves failed and complete run evidence.

The child science source remains byte-identical. All child artifacts are
archived before this OS call returns so an executor reset cannot erase the
only copy of the result handed to the parent orchestrator.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zipfile

ROOT = Path("/tmp/pft-cont-debb7f791085-r2/decentral_bridge/new_basis_typed_v3_retry1")
SOURCE_ROOT = Path("/workspace/scratch/debb7f791085/durable_live/new_basis_typed_v3")
SOURCE_SHA = "00214599edd3a56a1cd8a4934682d4f019b9cc48587ac05c0370db732ee0540b"
MANIFEST_SHA = "487be3c44b87850e88593fa73112d20fb1b8053a911429ed7a7a5e28da5f0574"
OUTPUT = ROOT / "actual_run"
ARCHIVE = ROOT / "complete_attempt.private.zip"
MAX_TOTAL = 2 * 1024 * 1024


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True,
                      allow_nan=False).encode() + b"\n"


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    if OUTPUT.exists() or ARCHIVE.exists():
        raise RuntimeError("Fresh retry output and archive required")
    volume = os.statvfs(ROOT)
    free = volume.f_bavail * volume.f_frsize
    if free < 32 * 1024 * 1024:
        raise RuntimeError("At least 32 MiB of real output filesystem capacity required")
    source_bytes = (SOURCE_ROOT / "check_new_basis_records.py").read_bytes()
    manifest_bytes = (SOURCE_ROOT / "SOURCE_MANIFEST.json").read_bytes()
    if digest(source_bytes) != SOURCE_SHA or digest(manifest_bytes) != MANIFEST_SHA:
        raise RuntimeError("Frozen science source or manifest changed")
    command = [
        sys.executable, "-B", str(SOURCE_ROOT / "check_new_basis_records.py"),
        "--task-root", "/tmp/pft-cont-debb7f791085-r2",
        "--extraction-root", "/workspace/scratch/debb7f791085/durable_live/actual_extraction_v3",
        "--numeric-reference", "/workspace/scratch/debb7f791085/durable_live/numeric_reduction_v2",
        "--output", str(OUTPUT),
        "--source-manifest", str(SOURCE_ROOT / "SOURCE_MANIFEST.json"),
        "--source-manifest-sha256", MANIFEST_SHA,
    ]
    started = time.monotonic()
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, encoding="utf-8")
    timed_out = False
    try:
        stdout, stderr = process.communicate(timeout=65)
    except subprocess.TimeoutExpired:
        timed_out = True
        process.terminate()
        try:
            stdout, stderr = process.communicate(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            stdout, stderr = process.communicate(timeout=2)
    controller = {
        "schema": "pft.new-basis-typed-storage-recovery-controller.v1",
        "child_command": command, "child_exit_code": process.returncode,
        "child_stdout": stdout, "child_stderr": stderr,
        "child_wall_seconds": time.monotonic() - started,
        "child_timeout": timed_out, "preflight_free_bytes": free,
        "science_source_sha256": SOURCE_SHA, "source_manifest_sha256": MANIFEST_SHA,
        "unchanged_science_source": True,
        "prior_failed_attempt_retained": True,
        "controller_source_sha256": digest(Path(__file__).read_bytes()),
        "archive_scope": "Frozen entry source/protocol/manifest, this controller, and child outputs; no original feature NPZ or model.",
    }
    artifacts = {}
    for name in ("check_new_basis_records.py", "PROTOCOL.json", "SOURCE_MANIFEST.json"):
        artifacts["source/" + name] = (SOURCE_ROOT / name).read_bytes()
    if digest(artifacts["source/check_new_basis_records.py"]) != SOURCE_SHA:
        raise RuntimeError("Entry source changed during child execution")
    artifacts["CONTROLLER.private.json"] = canonical(controller)
    artifacts["io_recovery_controller.py"] = Path(__file__).read_bytes()
    if OUTPUT.exists():
        paths = sorted(OUTPUT.iterdir())
        if len(paths) > 16:
            raise RuntimeError("Child artifact count exceeded bounded profile")
        for path in paths:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_TOTAL:
                raise RuntimeError("Unexpected child artifact")
            artifacts["actual_run/" + path.name] = path.read_bytes()
    if sum(map(len, artifacts.values())) > MAX_TOTAL:
        raise RuntimeError("Whole output archive exceeds 2 MiB uncompressed cap")
    identities = {name: {"bytes": len(raw), "sha256": digest(raw)}
                  for name, raw in artifacts.items()}
    artifacts["ARCHIVE_MANIFEST.private.json"] = canonical({
        "schema": "pft.bounded-retry-complete-archive.v1",
        "files": identities, "archive_manifest_not_self_hashed": True})
    with zipfile.ZipFile(ARCHIVE, "x", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=6) as archive:
        for name, raw in sorted(artifacts.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            archive.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED,
                             compresslevel=6)
    archive_raw = ARCHIVE.read_bytes()
    result = None
    if "actual_run/RESULT.json" in artifacts:
        try:
            result = json.loads(artifacts["actual_run/RESULT.json"])
        except Exception:
            pass
    summary = {
        "child_exit_code": process.returncode,
        "child_wall_seconds": controller["child_wall_seconds"],
        "science_status": result.get("status") if isinstance(result, dict) else None,
        "closed_new_basis_records": result.get("closed_new_basis_records") if isinstance(result, dict) else None,
        "archive_path": str(ARCHIVE), "archive_bytes": len(archive_raw),
        "archive_sha256": digest(archive_raw),
        "archive_base64": base64.b64encode(archive_raw).decode(),
        "files": identities,
    }
    print(json.dumps(summary, ensure_ascii=True, allow_nan=False))
    return 0 if process.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())

