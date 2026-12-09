"""Call the existing official artifacts route once; never execute the science job."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import stat
import subprocess
import time

ROOT = Path("/home/qian-qi/hepta-feedback-recovery-ef27-20261209-v1")
REQUEST = "hc-ef93589a693b701a4c4f3974e233f900ea3725b6"
MANIFEST_SHA = "5ddd24e84bdbc5dce991eac8a01b370545f4f6e75591b47aca241cb205945fa0"
TAR_SHA = "c25006f4dcd68ec0aa3140f63a7ab958ae706cc4813eb67f8f079b0ac83d834d"
PROVENANCE_SHA = "a8d0c545ce286cb2177680b86f73d0dc90dd95b20c559cbd21ec29f3ce1168b3"
INPUT_DIGEST = "b60ee7b58ebf17ea55c63f37fff4cbffe52cda187e5409bf10867d7298a35602"
MAX_BYTES = 10485760


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_new(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


os.umask(0o077)
for path in (ROOT, ROOT / "payloads"):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        raise RuntimeError("RECOVERY_DIRECTORY_IDENTITY_CHANGED")
if sha((ROOT / "reconstruction-provenance.json").read_bytes()) != PROVENANCE_SHA:
    raise RuntimeError("RECOVERY_PROVENANCE_CHANGED")
original_manifest = (ROOT / "original-execution-manifest.json").read_bytes()
if sha(original_manifest) != MANIFEST_SHA:
    raise RuntimeError("ORIGINAL_MANIFEST_PIN_CHANGED")

argv = ["/home/qian-qi/.local/bin/hepta-kaggle-account", "tomas", "batch", "artifacts",
        "--request-id", REQUEST, "--manifest-name", "hepta-execution-manifest.json",
        "--max-bytes", str(MAX_BYTES), "--cache-root", str(ROOT / "payloads"),
        "--cache-manifest-sha256", MANIFEST_SHA]
stdout_path = ROOT / "official-artifacts.stdout.json"
stderr_path = ROOT / "official-artifacts.stderr"
intent = {"schema": "hepta.official-artifact-recovery-invocation.v1", "command": argv,
          "provider_request_id": REQUEST, "kernel_id": 150745572, "notebook_version": 1,
          "manifest_sha256": MANIFEST_SHA, "max_collection_bytes": MAX_BYTES,
          "reconstruction_provenance_sha256": PROVENANCE_SHA,
          "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
          "scientific_reexecution": False, "release_code_modified": False}
write_new(ROOT / "official-artifacts-intent.json", (json.dumps(intent, sort_keys=True, indent=2) + "\n").encode())
out_fd = os.open(stdout_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
err_fd = os.open(stderr_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
started = time.monotonic()
with os.fdopen(out_fd, "wb") as out, os.fdopen(err_fd, "wb") as err:
    result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=err, check=False)
    out.flush()
    err.flush()
    os.fsync(out.fileno())
    os.fsync(err.fileno())
elapsed = time.monotonic() - started
raw = stdout_path.read_bytes()
raw_error = stderr_path.read_bytes()
summary = {"schema": "hepta.official-artifact-recovery-result.v1", "exit_code": result.returncode,
           "elapsed_seconds": elapsed, "ended_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
           "stdout": {"path": str(stdout_path), "bytes": len(raw), "sha256": sha(raw)},
           "stderr": {"path": str(stderr_path), "bytes": len(raw_error), "sha256": sha(raw_error)},
           "science_executed": False, "max_collection_bytes": MAX_BYTES}
try:
    response = json.loads(raw)
    receipt = response.get("result", response)
    expected_directory = Path("/home/qian-qi/.local/state/hepta-kaggle/requests") / REQUEST / "artifacts/v1"
    if result.returncode != 0 or response.get("ok") is False:
        raise RuntimeError("OFFICIAL_ARTIFACTS_DID_NOT_SUCCEED")
    expected = {"schema": "hepta-kaggle-download-v1", "request_id": REQUEST,
                "input_digest": INPUT_DIGEST, "notebook_version": 1,
                "directory": str(expected_directory), "remote_manifest_verified": True,
                "remote_manifest_name": "hepta-execution-manifest.json",
                "verification_policy": "fresh-manifest-and-recovered-cache-v1"}
    if any(receipt.get(key) != value for key, value in expected.items()):
        raise RuntimeError("OFFICIAL_RECEIPT_BINDING_UNEXPECTED")
    recovery = receipt.get("recovered_cache", {})
    expected_recovery = {"kernel_id": 150745572, "notebook_version": 1,
                         "manifest_sha256": MANIFEST_SHA, "payload_files": 895,
                         "terminal_observation": "original_fixed_version_COMPLETE",
                         "cloud_mutation_performed": False}
    if any(recovery.get(key) != value for key, value in expected_recovery.items()):
        raise RuntimeError("OFFICIAL_RECOVERY_PROOF_UNEXPECTED")
    declared = {item["path"]: {"bytes": item["bytes"], "sha256": item["sha256"]}
                for item in json.loads(original_manifest)["files"]}
    declared["hepta-execution-manifest.json"] = {"bytes": len(original_manifest), "sha256": MANIFEST_SHA}
    files = receipt.get("files", [])
    actual = {item["path"]: {"bytes": item["bytes"], "sha256": item["sha256"]} for item in files}
    if len(files) != 896 or actual != declared or receipt.get("total_bytes") != 3452357:
        raise RuntimeError("OFFICIAL_COMPLETE_MANIFEST_UNEXPECTED")
    target = expected_directory / "feedback_budget_evidence.tar.gz"
    if target.is_symlink():
        raise RuntimeError("PUBLISHED_ARCHIVE_SYMLINK")
    tar_bytes = target.read_bytes()
    if len(tar_bytes) != 639050 or sha(tar_bytes) != TAR_SHA:
        raise RuntimeError("PUBLISHED_ARCHIVE_READBACK_MISMATCH")
    retained_receipt = expected_directory / ".hepta-download-receipt.json"
    retained_bytes = retained_receipt.read_bytes()
    summary.update(ok=True, official_receipt_validated=True,
                   provider_request_id=REQUEST, kernel_id=150745572, notebook_version=1,
                   manifest_sha256=MANIFEST_SHA, artifact_count=len(files), total_bytes=receipt["total_bytes"],
                   verification_policy=receipt["verification_policy"],
                   retained_receipt={"path": str(retained_receipt), "bytes": len(retained_bytes),
                                     "sha256": sha(retained_bytes)},
                   evidence_tar={"path": str(target), "bytes": len(tar_bytes), "sha256": sha(tar_bytes)})
except (ValueError, TypeError, KeyError, OSError, RuntimeError) as exc:
    summary.update(ok=False, verification_error_type=type(exc).__name__, verification_error=str(exc))
body = (json.dumps(summary, sort_keys=True, indent=2) + "\n").encode()
write_new(ROOT / "official-artifacts-result.json", body)
print(json.dumps(summary, sort_keys=True))
raise SystemExit(0 if summary.get("ok") else 2)
