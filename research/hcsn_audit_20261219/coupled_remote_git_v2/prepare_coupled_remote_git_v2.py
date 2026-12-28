"""Version 2: prepare from immutable Git objects with no large stdin payload.

This is a static source/environment qualification. It does not execute grids.
Earlier launch_unknown preparations are separate and remain untouched.
"""
import argparse
import ast
import hashlib
import json
import os
import platform
import runpy
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

import numpy as np
import scipy

ORIGINAL = "3a507c58e802a2968fdd10a2e0c5a358bb47c11a"
PUBLISHED = "a6a01c1533d8966d6383086ba43092960ed201dc"
TEXT_FREEZE_SHA = "77d1cf0b9131441811921ea2f4e83893575d992b40f8bd8b4b0baff7c410ed68"
ORIGINAL_MANIFEST_SHA = "e7f7c4b6846d25a5edfe4c9271636837af7a53e92617c72ff78f75c5891e3019"
PREFIX = Path("research/hcsn_audit_20261219")
OLD_FREEZE = PREFIX/"coupled_remote_recovery_v1"
NEW_FREEZE = PREFIX/"coupled_remote_git_v2"
ORIGINAL_MANIFEST = PREFIX/"coupled_renewal_results/qualification_v2/manifest.json"
REPOSITORY = "https://github.com/TrillionniumFoundation/hepta-private-ci.git"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def dump(path, value):
    data = (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+"\n").encode("utf-8")
    put(path, data)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--expected-tool-sha256", required=True)
    args = parser.parse_args()
    root = args.root
    if root != Path("/tmp/hcsn-b963-coupled-git-v2") or root.exists() or root.is_symlink():
        raise ValueError("Only the distinct new exclusive v2 directory is permitted")
    tool = Path(__file__).read_bytes()
    if digest(tool) != args.expected_tool_sha256:
        raise ValueError("Preparation tool byte identity differs")
    actual = {"python": platform.python_version(), "numpy": np.__version__,
              "scipy": scipy.__version__, "machine": platform.machine()}
    required = {"python": "3.14.4", "numpy": "2.3.5", "scipy": "1.16.3", "machine": "x86_64"}
    if actual != required:
        raise ValueError("Predeclared numerical environment changed")
    if shutil.disk_usage(root.parent).free < 512*1024*1024:
        raise OSError("Insufficient staging disk space")
    root.mkdir(exist_ok=False)
    git = shutil.which("git")
    if git is None:
        raise FileNotFoundError("Git executable unavailable")
    environment = os.environ.copy()
    environment["GIT_TERMINAL_PROMPT"] = "0"

    def command(arguments, timeout=90):
        result = subprocess.run([git, "-C", str(root), *arguments],
                                capture_output=True, check=False, timeout=timeout, env=environment)
        if result.returncode:
            raise RuntimeError("Git command failed; operation="+arguments[0]+", exit="+str(result.returncode))
        return result.stdout

    def blob(commit, path):
        relative = PurePosixPath(str(path))
        if relative.is_absolute() or ".." in relative.parts or relative.parts[0] != "research":
            raise ValueError("Unexpected Git source path")
        return command(["show", commit+":"+str(relative)])

    command(["init", "--quiet"])
    command(["remote", "add", "origin", REPOSITORY])
    command(["fetch", "--quiet", "--no-tags", "--depth=1", "--filter=blob:none",
             "origin", ORIGINAL, PUBLISHED], timeout=120)
    command(["cat-file", "-e", ORIGINAL+"^{commit}"])
    command(["cat-file", "-e", PUBLISHED+"^{commit}"])
    original_data = blob(ORIGINAL, ORIGINAL_MANIFEST)
    if digest(original_data) != ORIGINAL_MANIFEST_SHA:
        raise ValueError("Original manifest bytes differ")
    original = json.loads(original_data)
    original_names = {item["path"] for item in [original["protocol"], *original["files"]]}
    original_names.add(str(ORIGINAL_MANIFEST))
    freeze_data = blob(PUBLISHED, OLD_FREEZE/"SOURCE_FREEZE.json")
    if digest(freeze_data) != TEXT_FREEZE_SHA:
        raise ValueError("Published text freeze bytes differ")
    freeze = json.loads(freeze_data)
    staged = []
    for item in [freeze["protocol"], *freeze["files"]]:
        commit = ORIGINAL if item["path"] in original_names else PUBLISHED
        data = blob(commit, item["path"])
        if len(data) != item["bytes"] or digest(data) != item["sha256"]:
            raise ValueError("Frozen source byte identity differs: "+item["path"])
        put(root/item["path"], data)
        staged.append(item["path"])
    put(root/OLD_FREEZE/"SOURCE_FREEZE.json", freeze_data)
    staged.append(str(OLD_FREEZE/"SOURCE_FREEZE.json"))
    protocol_data = (root/OLD_FREEZE/"protocol.json").read_bytes()
    protocol = json.loads(protocol_data)
    if protocol["required_environment"] != actual:
        raise ValueError("Published protocol environment differs")
    put(root/NEW_FREEZE/"protocol.json", protocol_data)
    new_tool_path = root/NEW_FREEZE/"prepare_coupled_remote_git_v2.py"
    put(new_tool_path, tool)
    staged.append(str(new_tool_path.relative_to(root)))
    syntax = []
    for name in staged:
        path = root/name
        if path.suffix == ".py":
            ast.parse(path.read_text(encoding="utf-8"), filename=name)
            syntax.append(name)
    executable = Path(sys.executable).resolve(strict=True)
    executable_data = executable.read_bytes()
    observed = {"schema": "hcsn.coupled.remote-static-environment.v2",
                "observed_at_utc": datetime.now(timezone.utc).isoformat(),
                **actual, "system": platform.system(),
                "executable_name": executable.name, "executable_bytes": len(executable_data),
                "executable_sha256": digest(executable_data),
                "staging_filesystem_free_bytes": shutil.disk_usage(root).free,
                "git_version": command(["--version"]).decode("utf-8").strip(),
                "scientific_grid_executions": 0}
    environment_data = dump(root/NEW_FREEZE/"REMOTE_ENVIRONMENT.json", observed)
    staged.append(str(NEW_FREEZE/"REMOTE_ENVIRONMENT.json"))
    sys.path.insert(0, str(root/PREFIX))
    sys.path.insert(0, str(root))
    module = runpy.run_path(str(root/PREFIX/"qualify_coupled_remote.py"), run_name="__static_check__")
    def identity(path):
        data = path.read_bytes()
        return {"path": str(path.relative_to(root)), "bytes": len(data), "sha256": digest(data)}
    manifest = {"schema": "hcsn.coupled.remote-source-freeze.v2",
                "original_source_commit": ORIGINAL,
                "published_text_freeze_commit": PUBLISHED,
                "original_source_manifest_sha256": ORIGINAL_MANIFEST_SHA,
                "protocol": identity(root/NEW_FREEZE/"protocol.json"),
                "files": [identity(root/name) for name in sorted(staged)],
                "static_checks": {"ast_parse_passed": sorted(syntax),
                                  "exact_wrapper_import_passed": True,
                                  "scientific_grid_executions": 0},
                "scope": "Independent immutable-Git preparation; earlier unknown jobs and directories were not reused."}
    manifest_data = dump(root/NEW_FREEZE/"manifest.json", manifest)
    manifest_sha = digest(manifest_data)
    module["verify"](root/NEW_FREEZE, manifest_sha)
    report = {"schema": "hcsn.coupled.remote-static-checks.v2", "status": "complete",
              "manifest_sha256": manifest_sha, "static_import_passed": True,
              "wrapper_manifest_verification_passed": True, "ast_parse_passed": sorted(syntax),
              "scientific_grid_executions": 0, "original_unknown_jobs_replayed": False,
              "new_preparation_method": "Pinned Git object reads; no stdin source bundle",
              "earlier_unknown_stdin_utf8_bytes": [134613, 18926],
              "old_target_directory_touched": False}
    report_data = dump(root/NEW_FREEZE/"STATIC_CHECKS.json", report)
    print(json.dumps({"status": "static_complete", "manifest_sha256": manifest_sha,
                      "manifest_text": manifest_data.decode("utf-8"),
                      "environment_text": environment_data.decode("utf-8"),
                      "static_report_text": report_data.decode("utf-8"),
                      "prepared_files": len(staged), "scientific_grid_executions": 0},
                     ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
