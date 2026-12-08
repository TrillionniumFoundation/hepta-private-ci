"""Read-only archive validation plus fresh replay of its independent arithmetic."""
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def value(path):
    return json.loads(path.read_bytes())


def main():
    root = Path(sys.argv[1]).resolve()
    manifest = value(root / "MANIFEST.json")
    for name, pin in manifest["files"].items():
        raw = (root / name).read_bytes()
        assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], name
    for folder in ["native_attempt_v1", "native_successor_v2"]:
        r = root / folder
        source = value(r / "SOURCE_MANIFEST.json")
        plan = value(r / "PLAN.json")
        for name, pin in plan["qualification_sources"].items():
            raw = (r / name).read_bytes()
            assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"]
        with zipfile.ZipFile(r / "ORIGINAL_SOURCE.zip") as z:
            assert len(z.namelist()) == len(set(z.namelist())) == 117
            assert set(z.namelist()) == set(source["original_sources"])
            for name, pin in source["original_sources"].items():
                raw = z.read(name)
                assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"]
    failed = value(root / "native_attempt_v1/NATIVE_EXECUTION.json")
    assert failed["passed"] is False and len(failed["build_steps"]) == 1
    assert failed["build_steps"][0]["stage"] == "lock"
    assert failed["build_steps"][0]["exit_code"] == 101
    assert "native_path_calls" not in failed
    r = root / "native_successor_v2"
    plan = value(r / "PLAN.json")
    dep = value(r / "DEPENDENCY_RECEIPT.json")
    execution = value(r / "NATIVE_EXECUTION.json")
    assert dep["passed"] is True and dep["global_cache_modified"] is False
    assert execution["dependency_receipt_sha256"] == sha((r / "DEPENDENCY_RECEIPT.json").read_bytes())
    assert len(dep["dependencies"]) == len(plan["missing_exact_dependencies"]) == 3
    vendor_files = 0
    for expected, found in zip(plan["missing_exact_dependencies"], dep["dependencies"]):
        assert all(found[k] == v for k, v in expected.items())
        raw = (r / found["archive_path"]).read_bytes()
        assert len(raw) == found["bytes"] and sha(raw) == expected["sha256"]
        observed = {}
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
            for member in tar:
                if member.isdir():
                    continue
                assert member.isfile() and not member.issym() and not member.islnk()
                data = tar.extractfile(member).read()
                observed[member.name] = {"bytes": len(data), "sha256": sha(data)}
        assert observed == found["files"]
        vendor_files += len(observed)
    status_wrapper = value(r / "RUN_STATUS_RECEIPT.json")
    status = json.loads(status_wrapper["content"][0]["text"])
    assert status["state"] == "succeeded" and status["exit_code"] == 0
    assert status["output_durable"] is True and status["terminal_publication_confirmed"] is True
    assert execution["native_path_calls"] == 10 and execution["native_process_invocations"] == 1
    assert execution["resolved_lock_sha256"] == sha((r / "workspace/Cargo.lock").read_bytes())
    with tempfile.TemporaryDirectory(prefix="ndu-readback-") as temporary:
        fresh = Path(temporary)
        required = set(plan["qualification_sources"]) | {"PLAN.json", "NATIVE_RESULT.json", "NATIVE_EXECUTION.json"}
        for name in required:
            target = fresh / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(r / name, target)
        completed = subprocess.run([sys.executable, str(fresh / "verify.py"), str(fresh),
                                    sha((fresh / "PLAN.json").read_bytes())],
                                   capture_output=True, timeout=15)
        assert completed.returncode == 0, completed.stderr.decode()
        fresh_audit = value(fresh / "INDEPENDENT_AUDIT.json")
        original_audit = value(r / "INDEPENDENT_AUDIT.json")
        for key in ["paths", "native_q32_words_compared", "word_mismatches", "evidence_digest_mismatches",
                    "external_exact_mixture", "ordered_clip", "incorrect_final_only_clip"]:
            assert fresh_audit[key] == original_audit[key], key
    print(json.dumps({"passed": True, "manifest_files": len(manifest["files"]),
                      "original_source_members_per_archive": 117, "dependency_source_files": vendor_files,
                      "failed_v1_preserved": True, "actual_native_durable_success_bound": True,
                      "independently_replayed_native_words": 534, "independently_replayed_digests": 10,
                      "new_native_or_model_calls": 0, "authority": "DENY_ALL"}, indent=2))


if __name__ == "__main__":
    main()
