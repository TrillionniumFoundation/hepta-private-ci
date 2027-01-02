"""Preserve qualification originals as Git blobs; never updates a branch."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import urllib.request

def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    root = args.directory.resolve(strict=True)
    repo = os.environ["GITHUB_REPOSITORY"]
    if repo != "TrillionniumFoundation/hepta-private-ci":
        raise ValueError("qualification repository identity")
    source = os.environ["GITHUB_SHA"]
    run_id = os.environ["GITHUB_RUN_ID"]
    attempt = os.environ["GITHUB_RUN_ATTEMPT"]
    if not re.fullmatch(r"[0-9a-f]{40}", source) or not run_id.isdigit() or attempt != "1":
        raise ValueError("source/run/attempt identity")
    paths = sorted(p for p in root.rglob("*") if p.is_file())
    if not paths or len(paths) > 128:
        raise ValueError("qualification output count")
    total = sum(p.stat().st_size for p in paths)
    if total > 100 * 1024 * 1024:
        raise ValueError("qualification output total exceeds 100 MiB")
    manifest = dict(schema="hcsn.qualification.git-originals.v1", repository=repo,
                    source_commit=source, run_id=run_id, run_attempt=1,
                    bytes=total, files=[], branch_updated=False)
    token = os.environ["GH_TOKEN"]
    for path in paths:
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError("qualification path outside output directory")
        raw = path.read_bytes()
        if len(raw) > 50 * 1024 * 1024:
            raise ValueError("qualification file exceeds 50 MiB")
        relative = path.relative_to(root).as_posix()
        if not re.fullmatch(r"[A-Za-z0-9_./-]+", relative):
            raise ValueError("qualification path characters")
        payload = json.dumps(dict(content=base64.b64encode(raw).decode("ascii"),
                                  encoding="base64")).encode()
        request = urllib.request.Request(
            "https://api.github.com/repos/" + repo + "/git/blobs", data=payload,
            headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
                     "Content-Type": "application/json", "X-GitHub-Api-Version": "2022-11-28"},
            method="POST")
        with urllib.request.urlopen(request, timeout=180) as response:
            result = json.load(response)
        expected = git_blob(raw)
        if result.get("sha") != expected:
            raise ValueError("uploaded Git blob identity differs")
        row = dict(path=relative, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                   git_blob=expected)
        manifest["files"].append(row)
        print("HCSN_GIT_ORIGINAL " + json.dumps(row, sort_keys=True), flush=True)
    raw = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    (root / "GIT_ORIGINALS.json").write_bytes(raw)
    print("HCSN_GIT_ORIGINALS_MANIFEST " + json.dumps(manifest, sort_keys=True), flush=True)

if __name__ == "__main__":
    main()
