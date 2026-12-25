"""Verify the prepared archive by local extraction only; never launch model code."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import zipfile

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent
TRANSFER = Path("/tmp/pft_53fa14228509_forward_rounding_attribution_deployment_v1")
AUDITED = Path("/workspace/scratch/53fa14228509/audit/promoted_forward_source")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    wall = time.perf_counter()
    metadata = json.loads((HERE / "DEPLOYMENT_MANIFEST.json").read_text())
    template = json.loads((HERE / "LAUNCH_ARGV_TEMPLATE.json").read_text())
    archive = TRANSFER / metadata["archive"]["name"]
    raw = archive.read_bytes()
    require(len(raw) == metadata["archive"]["bytes"] and sha(raw) == metadata["archive"]["sha256"],
            "prepared archive identity differs")
    require(metadata["source_entries"] == 24 and metadata["archive_members"] == 25,
            "exact prepared source set required")
    results = {}
    with tempfile.TemporaryDirectory(prefix="pft_attribution_unpack_", dir="/tmp") as temporary:
        destination = Path(temporary) / "bundle"
        script = template["extract_argv"][-1]
        for original, replacement in ((template["upload_target"], str(archive)),
                                      (metadata["remote_bundle"], str(destination))):
            require(script.count(repr(original)) == 1, "one exact local extraction substitution required")
            script = script.replace(repr(original), repr(replacement))
        command = [sys.executable, "-I", "-B", "-c", script]
        first = subprocess.run(command, capture_output=True, text=True, timeout=15, check=False)
        require(first.returncode == 0, "local extract failed: " + first.stderr)
        receipt = json.loads(first.stdout)
        require(receipt["scientific_experiment_executed"] is False and receipt["archive_members"] == 25,
                "extract receipt differs")
        second = subprocess.run(command, capture_output=True, text=True, timeout=15, check=False)
        require(second.returncode != 0 and "fresh destination required" in second.stderr,
                "repeated extraction must refuse existing target")
        with zipfile.ZipFile(archive) as packaged:
            require(len(packaged.namelist()) == 25 and set(packaged.namelist()) == set(metadata["files"]),
                    "archive entries differ")
            for name, item in metadata["files"].items():
                actual = (destination / name).read_bytes()
                require(actual == packaged.read(name) and len(actual) == item["bytes"]
                        and sha(actual) == item["sha256"], "extracted source differs: " + name)
        result_source = destination / "full_parameter_inverse/forward_rounding_attribution"
        freeze = (result_source / "SOURCE_FREEZE.json").read_bytes()
        require(sha(freeze) == metadata["source_freeze_sha256"], "new source manifest differs")
        for name, expected in json.loads(freeze)["files"].items():
            require(sha((result_source / name).read_bytes()) == expected, "manifest source identity differs")
        original = (result_source.parent / "SOURCE_FREEZE.json").read_bytes()
        require(sha(original) == "73b9b18072c755c39c5ec501aaadbccf1f1c88953821c4dbc9e567dbcaa33f9f",
                "original source freeze differs")
        for name, expected in json.loads(original)["files"].items():
            require(sha((result_source.parent / name).read_bytes()) == expected, "original scientific source differs")
        results.update(exact_25_member_extract=True, repeated_destination_rejected=True,
                       original_11_scientific_sources_unchanged=True)
    protocol = json.loads((SOURCE / "PROTOCOL.json").read_text())
    inspected = []
    for item in protocol["installed_transformers_sources"]:
        snapshot = AUDITED / Path(item["path"]).name
        content = snapshot.read_bytes()
        require(len(content) == item["bytes"] and sha(content) == item["sha256"], "local audited source snapshot differs")
        inspected.append({"module": item["module"], "sha256": item["sha256"], "bytes": item["bytes"]})
    result = {"schema": "pft.forward-rounding-attribution.local-deployment-validation.v1",
        "complete": True, **results, "source_manifest_sha256": metadata["source_freeze_sha256"],
        "archive": metadata["archive"], "locally_audited_runtime_snapshots": inspected,
        "actual_remote_installed_modules_checked_here": False, "scientific_experiment_executed": False,
        "torch_imported": "torch" in sys.modules, "remote_called": False,
        "wall_seconds": time.perf_counter()-wall,
        "scope": "concrete local ZIP/extract/source identities only; real runtime-source admission remains a remote prelaunch gate"}
    path = SOURCE / "LOCAL_DEPLOYMENT_VALIDATION.json"
    with path.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
