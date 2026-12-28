"""Run only the generated source-unpack script locally, then verify exact bytes."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ARCHIVE = Path("/workspace/scratch/53fa14228509/audit/two_token_protected_boundary_bundle_v1.zip")


def main():
    started = time.perf_counter()
    manifest = json.loads((HERE / "DEPLOYMENT_MANIFEST.json").read_text())
    template = json.loads((HERE / "LAUNCH_ARGV_TEMPLATE.json").read_text())
    raw = ARCHIVE.read_bytes()
    assert len(raw) == manifest["archive"]["bytes"]
    assert hashlib.sha256(raw).hexdigest() == manifest["archive"]["sha256"]
    assert template["source_manifest_sha256"] == manifest["source_freeze_sha256"]
    with tempfile.TemporaryDirectory(prefix="pft_two_token_unpack_") as directory:
        root = Path(directory)
        archive, destination = root / ARCHIVE.name, root / "bundle"
        shutil.copyfile(ARCHIVE, archive)
        program = template["extract_argv"][-1]
        assert hashlib.sha256(program.encode()).hexdigest() == template["extract_script_sha256"]
        program = program.replace(repr(template["upload_target"]), repr(str(archive)))
        program = program.replace(repr(manifest["remote_bundle"]), repr(str(destination)))
        command = [sys.executable, "-I", "-B", "-c", program]
        result = subprocess.run(command, capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, result.stderr
        receipt = json.loads(result.stdout)
        assert receipt["scientific_experiment_executed"] is False
        for name, item in manifest["files"].items():
            data = (destination / name).read_bytes()
            assert len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"]
        repeated = subprocess.run(command, capture_output=True, text=True, timeout=30)
        assert repeated.returncode != 0 and "fresh destination required" in repeated.stderr
    record = {"schema": "pft.two-token-protected-boundary.local-deployment-validation.v1",
        "source_freeze_sha256": manifest["source_freeze_sha256"],
        "archive_sha256": manifest["archive"]["sha256"], "members_verified": len(manifest["files"]),
        "first_local_unpack_returncode": result.returncode,
        "second_local_unpack_rejected_existing_destination": True,
        "wall_seconds": time.perf_counter() - started,
        "runtime_sources_not_executed": True, "actual_torch_or_model_executed": False,
        "remote_execution": False, "launch_bootstrap_executed": False,
        "scope": "Only path literals were substituted into the registered source-unpack script; every expected member byte remained fixed."}
    path = HERE.parent / "LOCAL_DEPLOYMENT_VALIDATION.json"
    with path.open("x") as stream:
        json.dump(record, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(record, sort_keys=True))


if __name__ == "__main__":
    main()
