"""One end-to-end stale-identity rejection plus retained numerical equality."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys


def main():
    root = Path(sys.argv[1]).resolve()
    out = root / "envelope_identity_cli_control_v1"
    out.mkdir(exist_ok=False)
    original = root / "cellhead_materializer_work/native_evidence_v1/lp-native-v1/candidate.json"
    value = json.loads(original.read_text())
    value["head"]["weights_q24"][0] += 1
    changed = out / "substituted_candidate.json"
    changed.write_text(json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n")
    command = [sys.executable, str(Path(__file__).with_name("q24_feature_envelopes.py")),
               "--profile", str(root / "cellhead_materializer_work/restored_native_inputs/router-study-v1/lambda-0p01-first_maximum/call-000000/profile.json"),
               "--request", str(root / "feedback_action_proposal_v1/REQUEST.json"),
               "--native-candidate", str(changed),
               "--native-result", str(root / "cellhead_materializer_work/LP_NATIVE_RESULT.json"),
               "--out", str(out / "rejected_analysis")]
    run = subprocess.run(command, capture_output=True, text=True, timeout=20)
    (out / "stdout.txt").write_text(run.stdout)
    (out / "stderr.txt").write_text(run.stderr)
    rejected = run.returncode != 0 and "canonical CellHead identity mismatch" in run.stderr
    no_result = not (out / "rejected_analysis/RESULT.json").exists()
    unchanged = {}
    for method in ("lp", "slsqp"):
        old = json.loads((root / f"feedback_action_feature_envelopes_{method}_v1/RESULT.json").read_text())
        new = json.loads((root / f"feedback_action_feature_envelopes_{method}_v2/RESULT.json").read_text())
        unchanged[method] = old["rows"] == new["rows"] and old["candidate_head_digest"] == new["candidate_head_digest"]
    result = {"schema": "hepta-q24-envelope-cli-identity-control-v1", "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "original_candidate_sha256": hashlib.sha256(original.read_bytes()).hexdigest(),
              "substituted_candidate_sha256": hashlib.sha256(changed.read_bytes()).hexdigest(),
              "command": command, "returncode": run.returncode, "substitution_rejected": rejected,
              "no_numeric_result_written": no_result, "retained_rows_unchanged": unchanged,
              "new_native_forwards": 0, "new_encoder_forwards": 0, "new_task_episodes": 0}
    (out / "RESULT.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    if not rejected or not no_result or not all(unchanged.values()):
        raise AssertionError("identity integration control failed")
    print(json.dumps({"substitution_rejected": rejected, "no_numeric_result_written": no_result,
                      "retained_rows_unchanged": unchanged}))


if __name__ == "__main__":
    main()
