"""Upload one already verified immutable Git blob through an existing normal gh client."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-new8-generate-7581f7a7-81f0-v1")
ARCHIVE = ROOT / "ORIGINAL_GENERATION_RESULTS.zip"
DEST = ROOT / "github_blob_upload_v1"
EXPECTED_SHA = "81e7ed4d802a1199674d2740d5e68a70babcc5b152183cb8d2abec124734b680"
EXPECTED_GIT = "56b4c1bfa1e2d4594b0e7904c78ef8cb514188fc"
EXPECTED_VERSION = "2050:976319:17598687:1797600002451685215:1797600002451685215"
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def version(path):
    st = path.stat(follow_symlinks=False)
    return ":".join(str(v) for v in (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns))
if ARCHIVE.is_symlink() or ARCHIVE.stat().st_nlink != 1 or version(ARCHIVE) != EXPECTED_VERSION:
    raise ValueError("Exact original archive identity required")
raw = ARCHIVE.read_bytes()
if len(raw) != 17598687 or sha(raw) != EXPECTED_SHA:
    raise ValueError("Exact original archive bytes required")
if hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() != EXPECTED_GIT:
    raise ValueError("Exact Git object identity required")
DEST.mkdir(mode=0o700, exist_ok=False)
client = shutil.which("gh")
report = {
    "schema": "new8-normal-gh-immutable-blob-upload-v1",
    "repository": "TrillionniumFoundation/hepta-private-ci",
    "archive_sha256": EXPECTED_SHA, "archive_git_blob": EXPECTED_GIT,
    "archive_version": EXPECTED_VERSION, "archive_bytes": len(raw),
    "gh_client_path": client, "credentials_inspected_or_printed": False,
    "login_refresh_account_switch_or_configuration_change": False,
    "refs_or_existing_files_changed": False, "model_or_quality_execution": False,
    "automatic_retry": False,
}
stdout = b""
stderr = b""
if client is None:
    report.update({"state": "gh_unavailable", "exit_code": None, "upload_attempted": False})
else:
    payload = json.dumps({"content": base64.b64encode(raw).decode("ascii"), "encoding": "base64"},
                         separators=(",", ":")).encode()
    if len(payload) > 33554432:
        raise ValueError("Bounded normal GitHub blob request")
    payload_path = DEST / "REQUEST_BODY.original.json"
    with payload_path.open("xb") as handle:
        handle.write(payload)
    os.chmod(payload_path, 0o600)
    report["payload_bytes"] = len(payload)
    report["payload_sha256"] = sha(payload)
    report["gh_client_file_sha256"] = sha(Path(client).resolve().read_bytes())
    argv = [client, "api", "--hostname", "github.com", "--method", "POST",
            "repos/TrillionniumFoundation/hepta-private-ci/git/blobs", "--input", str(payload_path)]
    report["argv"] = argv
    env = os.environ.copy()
    env.pop("GH_DEBUG", None)
    report["upload_attempted"] = True
    try:
        run = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, env=env, timeout=90, check=False)
        stdout, stderr = run.stdout, run.stderr
        report["exit_code"] = run.returncode
        report["state"] = "failed"
        if run.returncode == 0:
            answer = json.loads(stdout)
            if answer.get("sha") != EXPECTED_GIT:
                raise ValueError("Returned Git object identity differs")
            report["state"] = "uploaded_exact_immutable_blob"
    except subprocess.TimeoutExpired as exc:
        stdout, stderr = exc.stdout or b"", exc.stderr or b""
        report.update({"state": "upload_outcome_unknown_timeout", "exit_code": None})
if version(ARCHIVE) != EXPECTED_VERSION or ARCHIVE.read_bytes() != raw:
    raise ValueError("Original archive changed")
for name, data in (("STDOUT.original.bin", stdout), ("STDERR.original.bin", stderr)):
    with (DEST / name).open("xb") as handle:
        handle.write(data)
report["stdout_sha256"] = sha(stdout)
report["stderr_sha256"] = sha(stderr)
report["stdout_bytes"] = len(stdout)
report["stderr_bytes"] = len(stderr)
with (DEST / "RESULT.json").open("x") as handle:
    json.dump(report, handle, indent=2, sort_keys=True)
    handle.write("\n")
print(json.dumps(report, sort_keys=True), flush=True)
sys.exit(0 if report["state"] == "uploaded_exact_immutable_blob" else 2)
