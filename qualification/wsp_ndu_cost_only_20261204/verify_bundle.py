"""Read-only published-archive verification and exact semantic replay."""
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def scientific_result(value):
    value = json.loads(json.dumps(value))
    value.pop("evaluation_wall_seconds")
    for world in value["worlds"]:
        world["details"].pop("gzip_bytes")
        world["details"].pop("gzip_sha256")
    return value


def main():
    root = Path(sys.argv[1]).resolve()
    manifest = read(root / "MANIFEST.json")
    for name, pin in manifest["files"].items():
        raw = (root / name).read_bytes()
        assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], name
    plan = read(root / "PLAN.json")
    plan_sha = sha((root / "PLAN.json").read_bytes())
    expansions = {}
    for entry in read(root / "ARCHIVE_INDEX.json")["files"]:
        raw = gzip.decompress((root / entry["stored"]).read_bytes())
        assert len(raw) == entry["bytes"] and sha(raw) == entry["sha256"]
        assert entry["logical"] not in expansions
        expansions[entry["logical"]] = raw
    native_execution = read(root / "output/NATIVE_EXECUTION.json")
    assert native_execution["passed"] is True and native_execution["native_process_invocations"] == 1
    assert native_execution["all_sources_and_old_binary_unchanged"] is True
    status = json.loads(read(root / "NATIVE_STATUS_RECEIPT.json")["content"][0]["text"])
    assert status["state"] == "succeeded" and status["exit_code"] == 0
    assert status["output_durable"] is True and status["terminal_publication_confirmed"] is True
    prior_result = read(root / "output/PYTHON_RESULT.json")
    prior_audit = json.loads(expansions["output/INDEPENDENT_NATIVE_AUDIT.json"])
    with tempfile.TemporaryDirectory(prefix="ndu-cost-only-readback-") as name:
        fresh = Path(name)
        for path in set(plan["sources"]) | set(plan["inputs"]) | {"PLAN.json"}:
            target = fresh / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / path, target)
        evaluated = subprocess.run([sys.executable, str(fresh / "evaluate.py"), str(fresh), plan_sha],
                                   capture_output=True, timeout=plan["limits"]["evaluation_seconds"])
        assert evaluated.returncode == 0, evaluated.stderr.decode()
        actual_result = read(fresh / "output/PYTHON_RESULT.json")
        assert scientific_result(actual_result) == scientific_result(prior_result)
        for i in range(2):
            relative = f"output/WORLD_{i}_DETAILS.json.gz"
            assert json.loads(gzip.decompress((fresh / relative).read_bytes())) == json.loads(gzip.decompress((root / relative).read_bytes()))
        assert (fresh / "output/NATIVE_FIXTURES.json").read_bytes() == expansions["output/NATIVE_FIXTURES.json"]
        (fresh / "output/NATIVE_RESULT.json").write_bytes(expansions["output/NATIVE_RESULT.json"])
        shutil.copyfile(root / "output/NATIVE_EXECUTION.json", fresh / "output/NATIVE_EXECUTION.json")
        verified = subprocess.run([sys.executable, str(fresh / "verify_native.py"), str(fresh), plan_sha],
                                  capture_output=True, timeout=30)
        assert verified.returncode == 0, verified.stderr.decode()
        audit = read(fresh / "output/INDEPENDENT_NATIVE_AUDIT.json")
        prior_audit.pop("wall_seconds")
        audit.pop("wall_seconds")
        assert audit == prior_audit
    print(json.dumps({"passed": True, "manifest_files": len(manifest["files"]),
                      "native_paths_rechecked": prior_audit["native_paths"],
                      "native_q32_words_rechecked": prior_audit["q32_words_compared"],
                      "native_digests_rechecked": prior_audit["evidence_digests_compared"],
                      "native_states": sum(w["native_states"] for w in prior_result["worlds"]),
                      "augmented_states": sum(w["augmented_states"] for w in prior_result["worlds"]),
                      "B49_relative_negative_states_preserved": sum(w["policies"]["combined"]["comparisons"]["belief_only"]["state_cost_zero"]["strict_negative"] for w in prior_result["worlds"]),
                      "B49_relative_negative_augmented_states_preserved": sum(w["policies"]["combined"]["comparisons"]["belief_only"]["all_augmented_states"]["strict_negative"] for w in prior_result["worlds"]),
                      "new_native_or_model_calls": 0, "production_admission": False}, indent=2))


if __name__ == "__main__":
    main()
