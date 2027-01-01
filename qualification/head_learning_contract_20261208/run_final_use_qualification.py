#!/usr/bin/env python3
"""Fresh artifact owner, separate synthetic issuer, real native cold-load consumer."""
import argparse
import hashlib
import json
import os
import pathlib
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("--build", type=pathlib.Path, required=True)
parser.add_argument("--out", type=pathlib.Path, required=True)
args = parser.parse_args()
out = args.out.resolve()
out.mkdir(exist_ok=False)
build = args.build.resolve()
probe = str(build / "native_owner_probe")
issuer = str(build / "final_use_test_issuer")
fixture = pathlib.Path(__file__).with_name("fixture.json").resolve()
owner = out / "owner"
records = []


def run(label, command, expected_exit):
    try:
        result = subprocess.run(command, text=True, capture_output=True, check=False, timeout=10)
    except subprocess.TimeoutExpired:
        records.append({"case": label, "command": command, "timed_out": True})
        raise RuntimeError(f"{label} exceeded its 10-second process deadline")
    (out / (label + ".stdout")).write_text(result.stdout)
    (out / (label + ".stderr")).write_text(result.stderr)
    record = {"case": label, "command": command, "exit_code": result.returncode,
              "stdout_sha256": hashlib.sha256(result.stdout.encode()).hexdigest(),
              "stderr_sha256": hashlib.sha256(result.stderr.encode()).hexdigest()}
    for stream in (result.stdout, result.stderr):
        for line in stream.splitlines():
            if line.startswith("{"):
                record.setdefault("observations", []).append(json.loads(line))
    records.append(record)
    if (result.returncode == 0) != (expected_exit == 0):
        raise RuntimeError(f"unexpected outcome for {label}: {result.returncode}")
    if expected_exit:
        failures = [v for v in record.get("observations", []) if v.get("phase") == "failed"]
        if len(failures) != 1 or failures[0]["encoder_calls"] != 0:
            raise RuntimeError(f"{label} did not prove zero native encoder entries")
    return record


try:
    run("prepare", [probe, "prepare", str(owner), str(fixture)], 0)
    run("binding", [probe, "binding", str(owner), str(fixture)], 0)
    binding = str(out / "binding.stdout")
    cases = ["wrong_payload", "wrong_scope", "wrong_request", "wrong_subject",
             "expired", "revoked", "bad_signature", "valid"]
    for case in cases:
        authority = out / ("issuer_" + case)
        run("issue_" + case, [issuer, str(authority), binding, case], 0)
        command = [probe, "resume", str(owner), str(fixture),
                   str(authority / "trust.json"), str(authority / "grant.json")]
        record = run(case, command, 0 if case == "valid" else 1)
        if case == "valid":
            observed = record["observations"][0]
            expected = json.loads(fixture.read_text())["cases"]
            actual = [{"case": i, "action_logits_q24": row["expected_action_logits_q24"],
                       "value_q24": row["expected_value_q24"],
                       "uncertainty_q24": row["expected_uncertainty_q24"],
                       "abstain": row["expected_abstain"]}
                      for i, row in enumerate(expected)]
            if observed["outputs"] != actual or observed["encoder_calls"] != len(actual):
                raise RuntimeError("native full outputs or encoder entry counts differ")
            if observed["final_use_fence"] != "held_through_forward_and_validation":
                raise RuntimeError("missing fenced-consumer profile")
            run("replay_after_process_restart", command, 1)
            missing = command[:-1] + [str(out / "absent-grant.json")]
            run("missing_grant", missing, 1)
            fifo = out / "no-writer.fifo"
            os.mkfifo(fifo, 0o600)
            run("fifo_trust", command[:4] + [str(fifo), command[5]], 1)
            run("fifo_grant", command[:5] + [str(fifo)], 1)
            run("fifo_input", command[:3] + [str(fifo)] + command[4:], 1)
            link = out / "trust-link.json"
            link.symlink_to(authority / "trust.json")
            run("symlink_trust", command[:4] + [str(link), command[5]], 1)
            run("directory_trust", command[:4] + [str(out), command[5]], 1)
            large = out / "oversized-trust.json"
            large.write_bytes(b" " * 65_537)
            run("oversized_trust", command[:4] + [str(large), command[5]], 1)
    run("old_unfenced_resume_rejected", [probe, "resume", str(owner), str(fixture)], 1)
    result = {"status": "pass", "records": records,
              "artifact_authority": "DENY_ALL", "selection_or_evaluation_granted": False,
              "final_use_trust": "synthetic compatibility authority; no external rollback oracle",
              "private_keys_in_evidence": False}
except Exception as error:
    result = {"status": "fail", "error": str(error), "records": records}
    raise
finally:
    (out / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps({"status": result["status"], "cases": len(records), "result": str(out / "RESULT.json")}))
