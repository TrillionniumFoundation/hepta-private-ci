"""Recompute retained generation-prefix decisions and scores with no model calls."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path):
    return json.loads(path.read_text())


def need(condition, message):
    if not condition:
        raise ValueError(message)


def semantic_payload(value):
    """Execution paths change on relocation; all policy and score fields remain."""
    return {k: v for k, v in value.items() if k != "input_artifacts"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    manifest = read(root / "INPUT_MANIFEST.json")
    for entry in manifest["files"]:
        name = PurePosixPath(entry["path"])
        need(not name.is_absolute() and ".." not in name.parts, "unsafe input path")
        need(identity(root / str(name)) == {k: entry[k] for k in ("bytes", "sha256")},
             "input identity mismatch: " + str(name))
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    runtime = root / "original_execution" / "v2"
    controller = root / "source" / "generative_controller"
    logs = output / "logs"
    logs.mkdir()
    commands = []

    def run(name, script, arguments):
        command = [sys.executable, "-B", str(controller / script), *map(str, arguments)]
        result = subprocess.run(command, text=True, capture_output=True)
        (logs / (name + ".stdout")).write_text(result.stdout)
        (logs / (name + ".stderr")).write_text(result.stderr)
        commands.append({"name": name, "command": command, "exit_code": result.returncode})
        need(result.returncode == 0, name + " failed; inspect retained logs")

    selected = output / "decisions"
    run("freeze", "freeze_decisions.py", [
        "--inputs", runtime / "INPUTS.json", "--outputs", runtime / "OUTPUTS.json",
        "--runtime", runtime / "RUN_MANIFEST.json", "--fixed",
        runtime / "PREDICTIONS_FIXED_BEFORE_SCORING.json", "--out", selected])
    scoring = output / "scoring_inputs"
    run("prepare_scoring", "prepare_legacy_scoring.py", [
        "--bank", root / "provenance" / "historical_bank",
        "--arms", root / "provenance" / "numeric_arms",
        "--decisions", selected / "DECISIONS.json",
        "--marker", selected / "DECISIONS_FIXED_BEFORE_SCORING.json", "--out", scoring])
    score_path = output / "SCORES.json"
    run("score", "score_decisions.py", [
        "--decisions", selected / "DECISIONS.json",
        "--fixed", selected / "DECISIONS_FIXED_BEFORE_SCORING.json",
        "--targets", scoring / "TARGETS.json", "--numeric-qualities",
        scoring / "NUMERIC_QUALITIES.json", "--out", score_path])
    original = runtime / "controller"
    decision = read(selected / "DECISIONS.json")
    need(semantic_payload(decision) == semantic_payload(read(original / "DECISIONS.json")),
         "complete decision payload differs")
    need(semantic_payload(read(score_path)) == semantic_payload(read(original / "SCORES.json")),
         "complete score payload differs")
    for name in ("TARGETS.json", "NUMERIC_QUALITIES.json"):
        need(identity(scoring / name) == identity(original / name), name + " differs")
    binding = read(scoring / "SOURCE_BINDING.json")
    old_binding = read(original / "SOURCE_BINDING.json")
    for key in old_binding:
        if key not in ("decisions_sha256", "marker_sha256"):
            need(binding[key] == old_binding[key], "provenance differs: " + key)
    marker = read(selected / "DECISIONS_FIXED_BEFORE_SCORING.json")
    need(marker["decisions_sha256"] == identity(selected / "DECISIONS.json")["sha256"],
         "new decision marker mismatch")
    need(marker["reference_targets_read"] is False, "target-separation marker changed")
    receipt = {
        "schema": "hepta.ndu.pilot-v2-offline-replay-verification.v1", "passed": True,
        "input_files_verified": len(manifest["files"]), "model_calls_performed": 0,
        "gpu_calls_performed": 0, "complete_decision_payload_equal": True,
        "complete_score_payload_equal": True, "target_bytes_equal": True,
        "numeric_quality_bytes_equal": True, "historical_source_binding_equal": True,
        "policy_count": len(decision["policies"]), "packet_count": marker["packet_count"],
        "metadata_comparison": "Original absolute input paths and their derived decision file identities vary after relocation; every policy, measured cost, score, source digest and provenance payload is compared.",
        "original_outputs_identity": identity(runtime / "OUTPUTS.json"),
        "original_scores_identity": identity(original / "SCORES.json"),
        "replayed_scores_identity": identity(score_path), "commands": commands,
        "input_manifest_identity": identity(root / "INPUT_MANIFEST.json"),
    }
    (output / "REPLAY_VERIFICATION.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({k: receipt[k] for k in ("passed", "input_files_verified",
          "model_calls_performed", "policy_count", "packet_count")}))


if __name__ == "__main__":
    main()
