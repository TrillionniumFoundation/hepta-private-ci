"""Upload original immutable fit archives through an existing authorized gh session.

No authentication configuration or branch is changed. Every byte is checked
against the already-published archive index before the Git blob POST.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path("/home/qian-qi/hepta-receiver-information-dcd208d0bfcd")
INDEX_SHA256 = "6dc612800d53f5cbe0c62e389f2f0cf0610fb6a3da4ea58e522ecb5e825cca96"
REPOSITORY = "TrillionniumFoundation/hepta-private-ci"
NAMES = ["fit-65209-wide.tar.xz","fit-65209-late.tar.xz","fit-65311-wide.tar.xz","fit-65311-late.tar.xz","fit-65317-wide.tar.xz","fit-65317-late.tar.xz","fit-65323-wide.tar.xz","fit-65323-late.tar.xz"]
OUTPUT = ROOT / "fit-native-publication-01"


def write_private(path, data):
    with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    begin = time.perf_counter()
    OUTPUT.mkdir(mode=0o700, exist_ok=False)
    gh = shutil.which("gh")
    if gh is None:
        raise RuntimeError("existing gh executable unavailable; no login attempted")
    env = dict(os.environ)
    env["GH_PROMPT_DISABLED"] = "1"
    env.pop("GH_DEBUG", None)
    data = (ROOT / "fit-publication-01" / "INDEX.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != INDEX_SHA256:
        raise RuntimeError("frozen archive index differs")
    index = json.loads(data)
    artifacts = {x["artifact"]: x for x in index["archives"]}
    if len(artifacts) != 13 or len(set(NAMES)) != len(NAMES):
        raise RuntimeError("archive count or duplicate names")
    receipt = {
        "schema": "hepta.receiver-fit.native-git-blob-publication.v1",
        "repository": REPOSITORY,
        "index_sha256": INDEX_SHA256,
        "source_fit_manifest_sha256": index["fit_manifest_sha256"],
        "planned_archives": NAMES,
        "branch_changed": False,
        "new_authentication_attempted": False,
        "credential_bytes_exported": False,
        "automatic_retry": False,
        "entries": [],
        "complete": False,
    }
    for name in NAMES:
        entry = artifacts[name]
        if Path(name).name != name:
            raise RuntimeError("archive name escapes directory")
        raw = (ROOT / "fit-publication-01" / name).read_bytes()
        sha256 = hashlib.sha256(raw).hexdigest()
        git_sha = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if len(raw) != entry["bytes"] or sha256 != entry["sha256"] or git_sha != entry["git_blob"]:
            raise RuntimeError("archive bytes differ: " + name)
        request = OUTPUT / (name + ".REQUEST.json")
        write_private(request, json.dumps({"encoding": "base64", "content": base64.b64encode(raw).decode("ascii")}).encode())
        started = time.perf_counter()
        result = subprocess.run(
            [gh, "api", "--method", "POST", "repos/" + REPOSITORY + "/git/blobs", "--input", str(request)],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=150,
        )
        write_private(OUTPUT / (name + ".STDOUT.json"), result.stdout)
        write_private(OUTPUT / (name + ".STDERR.log"), result.stderr)
        if result.returncode != 0:
            raise RuntimeError("blob POST failed; see original receipt: " + name)
        answer = json.loads(result.stdout)
        if answer.get("sha") != git_sha:
            raise RuntimeError("returned Git SHA differs: " + name)
        readback = subprocess.run(
            [gh, "api", "repos/" + REPOSITORY + "/git/blobs/" + git_sha, "--jq", ".sha"],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=150,
        )
        write_private(OUTPUT / (name + ".READBACK.txt"), readback.stdout)
        write_private(OUTPUT / (name + ".READBACK_STDERR.log"), readback.stderr)
        if readback.returncode != 0 or readback.stdout.strip().decode("ascii") != git_sha:
            raise RuntimeError("remote blob readback differs: " + name)
        saved = {
            "artifact": name, "bytes": len(raw), "sha256": sha256, "git_blob": git_sha,
            "members": entry["members"], "wall_seconds": time.perf_counter() - started,
            "post_exit_code": result.returncode, "readback_exit_code": readback.returncode,
            "exact_local_digest_and_remote_git_sha": True,
        }
        receipt["entries"].append(saved)
        write_private(OUTPUT / (name + ".RECEIPT.json"), (json.dumps(saved, indent=2) + "\n").encode())
        # The request is an exact reproducible transport encoding of the retained
        # archive. Keep original API responses and receipt; remove only this
        # script's create-new private duplicate after matching remote readback.
        request.unlink()
        print(json.dumps(saved, sort_keys=True), flush=True)
    receipt["complete"] = True
    receipt["whole_wall_seconds"] = time.perf_counter() - begin
    write_private(OUTPUT / "PUBLICATION.json", (json.dumps(receipt, indent=2) + "\n").encode())
    directory = os.open(OUTPUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    print(json.dumps({"complete": True, "archives": len(receipt["entries"]),
                      "wall_seconds": receipt["whole_wall_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
