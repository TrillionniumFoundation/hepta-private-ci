"""Prepare exactly one frozen source snapshot and one pinned wheel; do not solve."""

import argparse
import ast
import hashlib
import json
from pathlib import Path
import posixpath
import subprocess
import time
import urllib.request

COMMIT = "032e6bc920dbe1d3811bfc7d98e325ec35ebd568"
TREE = "1b1a54dea1d8f01a9d0a2fcb0a793825c799e7bd"
BASE = "research/hcsn_continuation_20261218/inverse_target_learning/exact_latent_socp"
MANIFEST = "28ec32abb6560d8e91133923488c0adffab8c3ea6570331b9c0ae3e8dd438c5c"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--expected-tool-sha256", required=True)
    args = parser.parse_args()
    own_hash = digest(Path(__file__).read_bytes())
    if own_hash != args.expected_tool_sha256:
        raise ValueError("preparation tool identity mismatch")
    root = args.root.resolve()
    root.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    phases = []
    record = {"schema": "hcsn.exact-latent-socp.preparation.v1", "source_commit": COMMIT,
              "expected_tree": TREE, "manifest_sha256": MANIFEST, "tool_sha256": own_hash,
              "root": str(root), "solver_calls": 0, "empirical_training_executed": False,
              "phases": phases}
    objects = root / "git"
    objects.mkdir()
    src = root / "src"
    src.mkdir()
    log_index = 0

    def git(*arguments):
        nonlocal log_index
        tick = time.perf_counter()
        completed = subprocess.run(["/usr/bin/git", "-C", str(objects), *arguments],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180,
                                   check=False)
        item = {"operation": "git", "arguments": list(arguments), "exit_code": completed.returncode,
                "wall_seconds": time.perf_counter() - tick,
                "stdout_bytes": len(completed.stdout), "stderr_bytes": len(completed.stderr)}
        phases.append(item)
        if completed.stderr:
            path = root / ("git_stderr_" + str(log_index).zfill(3) + ".txt")
            path.write_bytes(completed.stderr)
            item["stderr_file"] = path.name
        log_index += 1
        if completed.returncode:
            raise RuntimeError("Git command failed; retained stderr and phase record")
        return completed.stdout

    try:
        git("init", "--quiet")
        git("remote", "add", "origin", "https://github.com/TrillionniumFoundation/hepta-private-ci.git")
        git("fetch", "--quiet", "--no-tags", "--depth=1", "--filter=blob:none", "origin", COMMIT)
        git("cat-file", "-e", COMMIT + "^{commit}")
        actual_tree = git("rev-parse", COMMIT + "^{tree}").decode().strip()
        if actual_tree != TREE:
            raise ValueError("commit tree identity mismatch")
        manifest_bytes = git("show", COMMIT + ":" + BASE + "/FROZEN_SOURCES_V1.json")
        if digest(manifest_bytes) != MANIFEST:
            raise ValueError("published manifest SHA256 mismatch")
        manifest = json.loads(manifest_bytes)
        identities = []
        for expected in manifest["files"]:
            relative = posixpath.normpath(BASE + "/" + expected["path"])
            if not relative.startswith("research/hcsn_continuation_20261218/inverse_target_learning/"):
                raise ValueError("unexpected source dependency path")
            data = git("show", COMMIT + ":" + relative)
            if len(data) != expected["bytes"] or digest(data) != expected["sha256"]:
                raise ValueError("published source identity mismatch: " + relative)
            target = src / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as handle:
                handle.write(data)
            if target.suffix == ".py":
                tick = time.perf_counter()
                ast.parse(data, filename=relative)
                phases.append({"operation": "ast_parse", "path": relative,
                               "wall_seconds": time.perf_counter() - tick})
            identities.append({"path": relative, "bytes": len(data), "sha256": digest(data)})
        manifest_target = src / BASE / "FROZEN_SOURCES_V1.json"
        manifest_target.write_bytes(manifest_bytes)
        identities.append({"path": BASE + "/FROZEN_SOURCES_V1.json",
                           "bytes": len(manifest_bytes), "sha256": MANIFEST})
        record["source_files"] = identities
        record["ast_python_files"] = sum(item["path"].endswith(".py") for item in identities)
        deps = json.loads((src / BASE / "DEPENDENCIES.json").read_text())
        wheel = deps["clarabel_wheel"]
        wheel_path = root / wheel["filename"]
        temporary = root / (wheel["filename"] + ".download.part")
        tick = time.perf_counter()
        size = 0
        hasher = hashlib.sha256()
        with urllib.request.urlopen(wheel["url"], timeout=60) as response, temporary.open("xb") as handle:
            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                size += len(chunk)
                if size > 10_000_000:
                    raise ValueError("unexpected wheel download size")
                hasher.update(chunk)
                handle.write(chunk)
        phases.append({"operation": "pinned_wheel_download", "bytes": size,
                       "wall_seconds": time.perf_counter() - tick})
        actual_hash = hasher.hexdigest()
        record["wheel"] = {"path": str(wheel_path), "bytes": size, "sha256": actual_hash,
                           "expected_sha256": wheel["sha256"], "url": wheel["url"]}
        if actual_hash != wheel["sha256"]:
            raise ValueError("downloaded wheel SHA256 mismatch; partial file retained")
        temporary.replace(wheel_path)
        record["status"] = "prepared"
    except Exception as error:
        record.update({"status": "preparation_failed", "exception_type": type(error).__name__,
                       "reason": str(error)})
    record["wall_seconds_before_receipt"] = time.perf_counter() - started
    (root / "preparation.json").write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"status": record["status"], "root": str(root), "source_commit": COMMIT,
                      "manifest_sha256": MANIFEST, "solver_calls": 0,
                      "wall_seconds_after_receipt": time.perf_counter() - started}, allow_nan=False))
    return 0 if record["status"] == "prepared" else 1


if __name__ == "__main__":
    raise SystemExit(main())
