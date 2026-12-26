"""Package exact committed sources without importing or running experiments."""

import argparse
import ast
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zlib


FILES = [
    "research/hcsn_boundary_only_20261219/boundary_only.py",
    "research/hcsn_boundary_only_20261219/direct_identification.py",
    "research/hcsn_boundary_only_20261219/test_boundary_only.py",
    "research/hcsn_boundary_only_20261219/test_direct_identification.py",
    "research/hcsn_boundary_only_20261219/run_experiment.py",
    "research/hcsn_audit_20261219/causal_population_completion_v1/coupled_flow.py",
    "research/hcsn_audit_20261219/causal_population_completion_v1/population_flow.py",
]


def build(root, commit, output, draft=False):
    if not draft and not re.fullmatch("[0-9a-f]{40}", commit or ""):
        raise ValueError("A frozen Git commit is required")
    files = {}
    for name in FILES:
        content = (root / name).read_bytes()
        ast.parse(content.decode(), filename=name)
        if not draft:
            expected = subprocess.run(["git", "show", commit + ":" + name], cwd=root,
                                      capture_output=True, check=True).stdout
            if content != expected:
                raise ValueError("Local source differs from frozen commit: " + name)
        files[name] = {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest(),
                       "content": content.decode()}
    bundle = {"schema": "hcsn.boundary-only.standalone.v1", "status": "draft" if draft else "frozen",
              "source_commit": commit, "qualification_seeds": [1301, 1302, 1303], "files": files,
              "provider_wall_limit_seconds": 600, "archive_budget_bytes": 4 * 1048576,
              "archive_name": "hcsn_boundary_qualification_v1.tar.gz",
              "receipt_name": "hcsn_boundary_wrapper_receipt.json", "automatic_retries": 0}
    raw = json.dumps(bundle, sort_keys=True, separators=(",", ":")).encode()
    payload_sha = hashlib.sha256(raw).hexdigest()
    encoded = base64.b85encode(zlib.compress(raw, level=9)).decode()
    bootstrap_path = Path(__file__).with_name("boundary_bootstrap.py")
    bootstrap = bootstrap_path.read_text()
    source = bootstrap + "\n\nif __name__ == '__main__':\n"
    source += f"    raise SystemExit(run_payload({encoded!r}, {payload_sha!r}))\n"
    ast.parse(source)
    if len(source.encode()) > 262144:
        raise ValueError("Payload exceeds the existing source size contract")
    if json.loads(zlib.decompress(base64.b85decode(encoded))) != bundle:
        raise ValueError("Payload round-trip mismatch")
    output.mkdir(parents=True, exist_ok=False)
    wrapper = output / "hcsn_boundary_qualification_v1.py"
    wrapper.write_text(source)
    manifest = {"schema": "hcsn.boundary-only.preparation.v1", "status": bundle["status"],
                "source_commit": commit, "source_file": wrapper.name,
                "source_bytes": wrapper.stat().st_size,
                "source_sha256": hashlib.sha256(wrapper.read_bytes()).hexdigest(),
                "payload_sha256": payload_sha,
                "bootstrap_sha256": hashlib.sha256(bootstrap_path.read_bytes()).hexdigest(),
                "builder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "files": {name: {key: row[key] for key in ("bytes", "sha256")} for name, row in files.items()},
                "artifacts": [bundle["archive_name"], bundle["receipt_name"]],
                "provider_wall_limit_seconds": 600, "collection_budget_bytes": 5 * 1048576,
                "archive_budget_bytes": bundle["archive_budget_bytes"],
                "scientific_execution_started": False, "payload_round_trip_equal": True,
                "request_id": "hcsn-boundary-only-56b131-qual-v1"}
    (output / "preparation.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--source-commit")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--draft", action="store_true")
    args = parser.parse_args()
    build(args.source_root, args.source_commit, args.output_dir, args.draft)
