"""Verify source identities and git apply in an isolated disposable checkout only."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile

transport = json.loads(Path(sys.argv[1]).read_bytes())
output = Path(sys.argv[2])
if output.exists():
    raise SystemExit("choose a new verification receipt path")
commands, checks = [], []
with tempfile.TemporaryDirectory(prefix="hepta-shared-retrieval-apply-") as temporary:
    work = Path(temporary)
    checkout = work / "repo"
    checkout.mkdir()
    patch_path = work / "candidate.patch"
    patch_path.write_bytes(transport["combined_patch"].encode())
    for item in transport["files"]:
        before = item["before"]
        if before is not None:
            data = before.encode()
            actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            if actual != item["identity"]["before_blob"]:
                raise RuntimeError("baseline Git blob mismatch: " + item["path"])
            target = checkout / item["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    for argv in (
        ["git", "init", "-q"],
        ["git", "apply", "--check", "--whitespace=error-all", str(patch_path)],
        ["git", "apply", "--whitespace=error-all", str(patch_path)],
    ):
        result = subprocess.run(argv, cwd=checkout, text=True, capture_output=True)
        commands.append(dict(argv=argv, exit_code=result.returncode,
                             stdout=result.stdout, stderr=result.stderr))
        if result.returncode:
            raise RuntimeError(json.dumps(commands))
    for item in transport["files"]:
        actual = (checkout / item["path"]).read_bytes()
        if actual != item["candidate"].encode():
            raise RuntimeError("candidate bytes differ: " + item["path"])
        digest = hashlib.sha256(actual).hexdigest()
        if digest != item["identity"]["candidate_sha256"]:
            raise RuntimeError("candidate digest differs: " + item["path"])
        checks.append(dict(path=item["path"], exact=True, sha256=digest))
    result = subprocess.run(["git", "apply", "--numstat", str(patch_path)],
                            cwd=checkout, text=True, capture_output=True, check=True)
    numstat = result.stdout
receipt = dict(source_commit=transport["manifest"]["source_commit"],
               status="git_apply_and_bytes_passed", commands=commands,
               candidate_checks=checks, numstat=numstat,
               rust_compilation=0, rust_tests=0, rustfmt=0, scientific_calls=0)
with output.open("x") as stream:
    stream.write(json.dumps(receipt, indent=2) + "\n")
print(json.dumps(dict(status=receipt["status"], candidates=len(checks))))
