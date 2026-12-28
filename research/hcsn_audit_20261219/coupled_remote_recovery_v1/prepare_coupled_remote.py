"""Stage exact published source bytes and static-only remote qualification."""
import ast
import hashlib
import json
import platform
import runpy
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

import numpy as np
import scipy


def write_json(path, value):
    text = json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+"\n"
    with path.open("x", encoding="utf-8") as stream:
        stream.write(text)
    return text


def main():
    request = json.load(sys.stdin)
    stage = Path(request["stage"])
    expected_stage = Path("/tmp/hcsn-b963-coupled-remote-repoaudit-v1")
    if stage != expected_stage or stage.exists() or stage.is_symlink():
        raise ValueError("Only the new exclusive task directory is allowed")
    payload = {}
    original = request["published"]
    new = request["new"]
    if len(original) != 11 or set(original) & set(new):
        raise ValueError("Unexpected original sources or duplicate new paths")
    syntax = []
    for path, item in original.items():
        data = item["content"].encode("utf-8")
        if len(data) != item["expected_bytes"] or hashlib.sha256(data).hexdigest() != item["expected_sha256"]:
            raise ValueError("Published source identity differs: "+path)
        payload[path] = data
    for path, content in new.items():
        payload[path] = content.encode("utf-8")
    for name, data in payload.items():
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] != "research":
            raise ValueError("Unsafe relative staging path")
        if path.suffix == ".py":
            ast.parse(data.decode("utf-8"), filename=name)
            syntax.append(name)
    actual = {"python": platform.python_version(), "numpy": np.__version__,
              "scipy": scipy.__version__, "machine": platform.machine()}
    protocol_path = "research/hcsn_audit_20261219/coupled_remote_recovery_v1/protocol.json"
    protocol = json.loads(payload[protocol_path])
    if actual != protocol["required_environment"]:
        raise ValueError("Predeclared remote environment changed")
    if shutil.disk_usage(stage.parent).free < protocol["execution_limits"]["minimum_free_bytes"]:
        raise OSError("Insufficient disk space")
    stage.mkdir(exist_ok=False)
    for name, data in payload.items():
        destination = stage/name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(data)
    freeze = stage/Path(protocol_path).parent
    executable = Path(sys.executable).resolve(strict=True)
    executable_data = executable.read_bytes()
    environment = {"schema": "hcsn.coupled.remote-static-environment.v1",
                   "observed_at_utc": datetime.now(timezone.utc).isoformat(),
                   **actual, "system": platform.system(),
                   "executable_name": executable.name,
                   "executable_bytes": len(executable_data),
                   "executable_sha256": hashlib.sha256(executable_data).hexdigest(),
                   "staging_filesystem_free_bytes": shutil.disk_usage(stage).free,
                   "scientific_grid_executions": 0,
                   "identity_scope": "Public interpreter/library/platform identities; no account, endpoint or host credential data."}
    environment_path = freeze/"REMOTE_ENVIRONMENT.json"
    environment_text = write_json(environment_path, environment)
    def identity(path):
        data = path.read_bytes()
        return {"path": str(path.relative_to(stage)), "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest()}
    files = [identity(stage/name) for name in sorted(payload) if name != protocol_path]
    files.append(identity(environment_path))
    manifest = {"schema": "hcsn.coupled.remote-source-freeze.v1",
                "original_source_commit": protocol["source_commit"],
                "original_source_manifest_sha256": protocol["original_source_manifest_sha256"],
                "protocol": identity(stage/protocol_path), "files": files,
                "static_checks": {"ast_parse_passed": sorted(syntax),
                                  "scientific_grid_executions": 0},
                "scope": "Frozen independent cross-host reproduction/refinement; no scientific grid run during preparation."}
    manifest_path = freeze/"manifest.json"
    manifest_text = write_json(manifest_path, manifest)
    manifest_sha256 = identity(manifest_path)["sha256"]
    sys.path.insert(0, str(stage/"research/hcsn_audit_20261219"))
    sys.path.insert(0, str(stage))
    module = runpy.run_path(str(stage/"research/hcsn_audit_20261219/qualify_coupled_remote.py"),
                           run_name="__static_check__")
    verified = module["verify"](freeze, manifest_sha256)
    if verified != protocol:
        raise ValueError("Static wrapper protocol identity check failed")
    print(json.dumps({"status": "static_complete", "manifest_sha256": manifest_sha256,
                      "manifest_text": manifest_text, "environment_text": environment_text,
                      "published_source_files_verified": len(original),
                      "new_authored_files_staged": len(new),
                      "ast_files": sorted(syntax), "static_import_passed": True,
                      "wrapper_manifest_verification_passed": True,
                      "scientific_grid_executions": 0}, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
