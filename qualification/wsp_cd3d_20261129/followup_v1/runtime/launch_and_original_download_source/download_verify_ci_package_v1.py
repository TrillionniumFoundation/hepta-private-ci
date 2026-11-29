#!/usr/bin/env python3
"""Download and verify one GitHub CI package as data; never execute a packaged file."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import tarfile
import time
import urllib.parse
import urllib.request
import zipfile

COMMIT = "c1ae4b51f70224a1c75e5c01449d627b959c1dfa"
TREE = "ea9414687baacabd33b3ba9e8cbe43d41c3238b2"
RUN = 46227854140
ATTEMPT = 1
LOCK_SHA = "fbf014467cade82c182646e3a19ad54a3890e8d2e3c2cf90a770133847f4c26b"
EXPECTED_FILES = {
    "bin/hepta-runtime",
    "bin/weight-source-bound-research",
    "bin/weight-smallhcsn-research",
    "bin/weight-smallhcsn-hidden-research",
}
MAX_ZIP = 256 * 1024**2
MAX_FILE = 512 * 1024**2
MAX_TOTAL = 1024**3


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def create(path, raw, mode=0o600):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def save(path, value):
    return create(path, (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode())


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--artifact-json", required=True)
    parser.add_argument("--download-url", required=True)
    args = parser.parse_args()
    root = args.root
    require(root.is_absolute() and root.parent.resolve(strict=True) == root.parent,
            "canonical existing parent required")
    root.mkdir(mode=0o700)
    require(root.resolve(strict=True) == root and stat.S_IMODE(root.stat().st_mode) == 0o700,
            "private fresh destination required")
    artifact = parse(args.artifact_json)
    url = urllib.parse.urlsplit(args.download_url)
    require(url.scheme == "https" and url.hostname.endswith(".oaiusercontent.com"),
            "exact connector HTTPS storage URL required")
    require(artifact["workflow_run"]["id"] == RUN
            and artifact["workflow_run"]["head_sha"] == COMMIT
            and artifact["name"] == "weight-source-bound-research-" + COMMIT + "-" + str(ATTEMPT)
            and artifact["expired"] is False, "wrong original CI artifact")
    require(type(artifact["id"]) is int and artifact["id"] > 0
            and type(artifact["size_in_bytes"]) is int
            and 0 < artifact["size_in_bytes"] <= MAX_ZIP, "artifact bound")
    expected = artifact["digest"]
    require(isinstance(expected, str) and expected.startswith("sha256:")
            and len(expected) == 71 and set(expected[7:]) <= set("0123456789abcdef"),
            "GitHub artifact digest required")
    start = time.monotonic()
    save(root / "DOWNLOAD_INTENT_V1.json", {
        "schema": "hepta.avtext-ci-package.download-intent.v1", "artifact": artifact,
        "download_host": url.hostname, "source_commit": COMMIT, "source_tree": TREE,
        "run_id": RUN, "run_attempt": ATTEMPT, "model_forwards": 0,
        "source_sha256": sha(Path(__file__).read_bytes()), "automatic_retry": False,
    })
    partial = root / "source-bound-package.zip.partial"
    total = 0
    try:
        fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        digest = hashlib.sha256()
        with os.fdopen(fd, "wb") as out, urllib.request.urlopen(args.download_url, timeout=45) as response:
            require(response.status == 200, "HTTP download not successful")
            while True:
                require(time.monotonic() - start <= 180, "download wall bound")
                block = response.read(65536)
                if not block:
                    break
                total += len(block)
                require(total <= artifact["size_in_bytes"], "download exceeds artifact size")
                digest.update(block)
                out.write(block)
            out.flush()
            os.fsync(out.fileno())
        require(total == artifact["size_in_bytes"] and digest.hexdigest() == expected[7:],
                "downloaded archive identity differs")
        archive_path = root / "source-bound-package.zip"
        os.link(partial, archive_path)
        partial.unlink()
        sync_dir(root)
        verified = []
        with zipfile.ZipFile(archive_path) as zipped:
            infos = zipped.infolist()
            require(len(infos) == 2 and {row.filename for row in infos} ==
                    {"manifest.json", "weight-source-bound-research.tar.gz"},
                    "closed two-member CI ZIP required")
            require(all(not row.is_dir() and not stat.S_ISLNK(row.external_attr >> 16) for row in infos),
                    "regular archive members required")
            info = zipped.getinfo("manifest.json")
            require(0 < info.file_size <= 65536, "manifest bound")
            manifest_raw = zipped.read("manifest.json")
            manifest = parse(manifest_raw)
            require(manifest["schema"] == "hepta.weight.research-executable-package.v1"
                    and manifest["source_commit"] == COMMIT and manifest["source_tree"] == TREE
                    and manifest["cargo_lock_sha256"] == LOCK_SHA, "manifest source identity differs")
            require(str(manifest["run_id"]) == str(RUN) and str(manifest["run_attempt"]) == str(ATTEMPT),
                    "manifest run identity differs")
            require(manifest["rustc"].startswith("rustc 1.95.0 ")
                    and manifest["cargo"].startswith("cargo 1.95.0 ")
                    and manifest["build_command"] ==
                    "cargo build --locked --all-features --release --bins --examples",
                    "manifest toolchain or build differs")
            require(manifest["model_execution_performed"] is False
                    and manifest["deployment_performed"] is False
                    and manifest["production_eligible"] is False, "unsupported package claim")
            rows = manifest["files"]
            require(len(rows) == 4 and {row["path"] for row in rows} == EXPECTED_FILES,
                    "closed four-binary manifest required")
            by_name = {row["path"]: row for row in rows}
            require(all(type(row["bytes"]) is int and 0 < row["bytes"] <= MAX_FILE
                        and len(row["sha256"]) == 64
                        and set(row["sha256"]) <= set("0123456789abcdef")
                        and row["mode"] == "0755" for row in rows), "binary bounds")
            require(sum(row["bytes"] for row in rows) <= MAX_TOTAL, "package total bound")
            tar_info = zipped.getinfo("weight-source-bound-research.tar.gz")
            require(0 < tar_info.file_size <= MAX_ZIP, "compressed tar bound")
            selected = root / "bin"
            selected.mkdir(mode=0o700)
            seen = set()
            with zipped.open(tar_info) as compressed, tarfile.open(fileobj=compressed, mode="r|gz") as tar:
                for entry in tar:
                    require(entry.name not in seen, "duplicate tar member")
                    seen.add(entry.name)
                    require(entry.isfile() and not entry.issym() and not entry.islnk()
                            and entry.name in EXPECTED_FILES | {"manifest.json"},
                            "closed regular tar members required")
                    expected_size = len(manifest_raw) if entry.name == "manifest.json" else by_name[entry.name]["bytes"]
                    expected_sha = sha(manifest_raw) if entry.name == "manifest.json" else by_name[entry.name]["sha256"]
                    require(entry.size == expected_size, "tar size differs")
                    stream = tar.extractfile(entry)
                    require(stream is not None, "tar regular payload missing")
                    out = None
                    output_path = None
                    if entry.name == "bin/hepta-runtime":
                        output_path = selected / "hepta-runtime"
                        fd = os.open(output_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o700)
                        out = os.fdopen(fd, "wb")
                    observed = 0
                    digest = hashlib.sha256()
                    try:
                        while True:
                            require(time.monotonic() - start <= 180, "package I/O wall bound")
                            block = stream.read(65536)
                            if not block:
                                break
                            observed += len(block)
                            require(observed <= expected_size, "tar member excess")
                            digest.update(block)
                            if out is not None:
                                out.write(block)
                        if out is not None:
                            out.flush()
                            os.fsync(out.fileno())
                    finally:
                        stream.close()
                        if out is not None:
                            out.close()
                    require(observed == expected_size and digest.hexdigest() == expected_sha,
                            "full tar payload identity differs")
                    verified.append({"path": entry.name, "bytes": observed, "sha256": digest.hexdigest(),
                                     "extracted_path": str(output_path) if output_path else None})
            require(seen == EXPECTED_FILES | {"manifest.json"}, "missing tar member")
            manifest_pin = create(root / "manifest.json", manifest_raw)
        binary = root / "bin/hepta-runtime"
        with binary.open("rb") as stream:
            require(hashlib.file_digest(stream, "sha256").hexdigest() ==
                    by_name["bin/hepta-runtime"]["sha256"], "extracted executable readback differs")
        sync_dir(selected)
        sync_dir(root)
        receipt = {
            "schema": "hepta.avtext-ci-package.download-verify.v1",
            "status": "EXACT_CI_ARTIFACT_AND_ALL_PACKAGE_BYTES_VERIFIED_NO_EXECUTION",
            "artifact": artifact, "archive_path": str(archive_path),
            "archive_bytes": total, "archive_sha256": expected[7:],
            "manifest": manifest_pin, "source_commit": COMMIT, "source_tree": TREE,
            "cargo_lock_sha256": LOCK_SHA, "run_id": RUN, "run_attempt": ATTEMPT,
            "all_payloads": verified, "selected_binary": str(binary),
            "source_sha256": sha(Path(__file__).read_bytes()),
            "external_wall_seconds": time.monotonic() - start, "model_forwards": 0,
            "binary_executions": 0, "cargo_invocations": 0, "automatic_retry": False,
        }
        output = save(root / "CI_PACKAGE_CUSTODY_V1.json", receipt)
        sync_dir(root)
        print(json.dumps(output))
        return 0
    except BaseException as error:
        failure = {"schema": "hepta.avtext-ci-package.download-failure.v1",
                   "type": type(error).__name__, "message": str(error),
                   "artifact_id": artifact["id"], "observed_download_bytes": total,
                   "external_wall_seconds": time.monotonic() - start,
                   "source_commit": COMMIT, "model_forwards": 0,
                   "binary_executions": 0, "automatic_retry": False}
        output = save(root / "DOWNLOAD_FAILURE_V1.json", failure)
        print(json.dumps({"failure": failure, "receipt": output}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
