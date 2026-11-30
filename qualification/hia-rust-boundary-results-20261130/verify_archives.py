"""Verify both complete archived executions, including the native ELF bytes."""
from pathlib import Path, PurePosixPath
import base64
import hashlib
import io
import json
import re
import zipfile

ROOT = Path(__file__).resolve().parent
runs = json.loads((ROOT / "RUNS.json").read_bytes())["runs"]
for run in runs:
    encoded = (ROOT / run["archive_file"]).read_bytes()
    if len(encoded) != run["encoded_bytes"] or not encoded.endswith(b"\n"):
        raise ValueError("encoded length")
    raw = base64.b64decode(encoded[:-1], validate=True)
    if len(raw) != run["zip_bytes"] or hashlib.sha256(raw).hexdigest() != run["zip_sha256"]:
        raise ValueError("archive identity")
    with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
        names = bundle.namelist()
        if len(names) != run["raw_files"] or len(names) != len(set(names)):
            raise ValueError("archive cardinality")
        if any(PurePosixPath(name).is_absolute() or ".." in PurePosixPath(name).parts for name in names):
            raise ValueError("archive path")
        manifest_raw = bundle.read("MANIFEST.json")
        if manifest_raw != (ROOT / run["manifest_file"]).read_bytes():
            raise ValueError("published manifest differs")
        manifest = json.loads(manifest_raw)["files"]
        if len(manifest) != run["manifest_files"]:
            raise ValueError("manifest cardinality")
        if set(names) != set(manifest) | {"MANIFEST.json"}:
            raise ValueError("manifest coverage")
        for name, pin in manifest.items():
            payload = bundle.read(name)
            if len(payload) != pin["bytes"] or hashlib.sha256(payload).hexdigest() != pin["sha256"]:
                raise ValueError("file pin: " + name)
        result = json.loads(bundle.read("CROSS_RUNTIME_RESULT.json"))
        if result["status"] != "passed" or result["counts"] != run["checks"]:
            raise ValueError("archived result declaration")
        log = re.sub(r"\x1b\[[0-9;]*m", "", bundle.read("logs/crate-tests.log").decode("utf-8"))
        if run["crate_summary"] not in log:
            raise ValueError("crate summary differs")
        gates = json.loads(bundle.read("GATES.json"))
        if gates["caller_format_changed"] != (run["key"] == "first"):
            raise ValueError("format failure history")
        if gates["tracked_format_diff"] or not gates["crate_tests_completed"]:
            raise ValueError("repository gates")
        if ("FAILURE.json" in names) != (run["key"] == "first"):
            raise ValueError("failure preservation")
    print(json.dumps({"run": run["run_id"], "archive_files": len(names),
                      "manifest_files_verified": len(manifest), "fresh_execution": False,
                      "check": "archive integrity only, not independent execution authentication"}))
