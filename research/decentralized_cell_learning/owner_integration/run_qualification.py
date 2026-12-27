"""Run unchanged native owner/fence callers with the actual ridge candidate fixture."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parent
QUALIFICATION = ROOT.parents[2] / "qualification/head_learning_contract_20261208"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    out, build = args.out.resolve(), args.build.resolve()
    out.mkdir(parents=True, exist_ok=False)
    fixture = ROOT / "trusted_fixture.json"
    provenance = json.loads((ROOT / "fixture_provenance.json").read_text())
    if sha(fixture) != provenance["trusted_fixture_sha256"]:
        raise ValueError("trusted fixture changed")
    if sha(ROOT / "PROTOCOL.md") != provenance["protocol_sha256"]:
        raise ValueError("protocol changed after fixture preparation")
    binaries = {name: build / name for name in
                ("native_owner_probe", "final_use_test_issuer", "final_use_forward_tests")}
    records = []
    start = time.perf_counter_ns()
    result = {"status": "running", "profile": "hepta.ridge-owner-integration.qualification.v1",
              "fixture_sha256": sha(fixture), "provenance_sha256": sha(ROOT / "fixture_provenance.json"),
              "runner_sha256": sha(Path(__file__)), "protocol_sha256": sha(ROOT / "PROTOCOL.md"),
              "binaries": {name: {"path": str(path), "sha256": sha(path)} for name, path in binaries.items()},
              "unchanged_qualification_sources": {path.name: sha(path) for path in
                  sorted(QUALIFICATION.iterdir()) if path.suffix in (".rs", ".py")},
              "records": records, "candidate_only": True, "artifact_authority": "DENY_ALL",
              "synthetic_owner": True, "provided_feature_encoder": True,
              "production_training_lineage_complete": False, "production_activation": False,
              "selection_or_evaluation_granted": False, "useful_work_certified": False,
              "final_use_trust": "existing synthetic compatibility authority; no external rollback oracle",
              "private_keys_copied_into_evidence": False,
              "temporary_directory_parent": tempfile.gettempdir()}

    def run(label, command, accepted=True, negative_probe=False, timeout=10):
        tick = time.perf_counter_ns()
        try:
            completed = subprocess.run([str(x) for x in command], text=True, capture_output=True,
                                       timeout=timeout, check=False)
        except subprocess.TimeoutExpired:
            records.append({"case": label, "command": [str(x) for x in command],
                            "timed_out": True, "wall_ns": time.perf_counter_ns() - tick})
            raise RuntimeError(f"{label} exceeded {timeout} seconds")
        stdout, stderr = out / (label + ".stdout"), out / (label + ".stderr")
        stdout.write_text(completed.stdout)
        stderr.write_text(completed.stderr)
        observed = []
        for stream in (completed.stdout, completed.stderr):
            for line in stream.splitlines():
                if line.startswith("{"):
                    observed.append(json.loads(line))
        record = {"case": label, "command": [str(x) for x in command],
                  "exit_code": completed.returncode, "wall_ns": time.perf_counter_ns() - tick,
                  "stdout_sha256": sha(stdout), "stderr_sha256": sha(stderr), "observations": observed}
        records.append(record)
        if (completed.returncode == 0) != accepted:
            raise RuntimeError(f"unexpected process outcome for {label}: {completed.returncode}")
        if negative_probe:
            failures = [x for x in observed if x.get("phase") == "failed"]
            if len(failures) != 1 or failures[0]["encoder_calls"] != 0:
                raise RuntimeError(f"{label} did not reject before native encoder entry")
        return record

    runtime = None
    try:
        run("fence_tests", [binaries["final_use_forward_tests"], "--nocapture"], timeout=30)
        if "4 passed; 0 failed" not in (out / "fence_tests.stdout").read_text():
            raise RuntimeError("expected four existing fence tests were not all executed")
        with tempfile.TemporaryDirectory(prefix="hepta-ridge-owner-") as temporary:
            runtime = Path(temporary)
            owner = runtime / "owner"
            probe, issuer = binaries["native_owner_probe"], binaries["final_use_test_issuer"]
            prepared = run("prepare", [probe, "prepare", owner, fixture])["observations"][0]
            if (prepared["contract_digest"] != provenance["expected_contract_digest"]
                    or prepared["authority"] != "DENY_ALL" or not prepared["candidate_only"]):
                raise RuntimeError("publication changed the expected semantic pin or authority posture")
            binding = run("binding", [probe, "binding", owner, fixture])["observations"][0]
            if binding["forward_calls"] != 0 or not binding["candidate_only"]:
                raise RuntimeError("binding entered the encoder or changed candidate posture")
            binding_file = out / "binding.stdout"
            for case in ("wrong_payload", "wrong_scope", "wrong_request", "wrong_subject",
                         "expired", "revoked", "bad_signature", "valid"):
                authority = runtime / ("issuer_" + case)
                issued = run("issue_" + case, [issuer, authority, binding_file, case])["observations"][0]
                if issued["private_key_written"] or issued["trust"] != "synthetic_qualification_only":
                    raise RuntimeError("qualification issuer boundary changed")
                public = out / ("issuer_" + case)
                public.mkdir()
                for name in ("trust.json", "grant.json"):
                    shutil.copyfile(authority / name, public / name)
                command = [probe, "resume", owner, fixture, authority / "trust.json", authority / "grant.json"]
                record = run(case, command, accepted=case == "valid", negative_probe=case != "valid")
                if case != "valid":
                    continue
                actual = record["observations"][0]
                cases = json.loads(fixture.read_text())["cases"]
                expected = [{"case": i, "action_logits_q24": row["expected_action_logits_q24"],
                             "value_q24": row["expected_value_q24"],
                             "uncertainty_q24": row["expected_uncertainty_q24"],
                             "abstain": row["expected_abstain"]} for i, row in enumerate(cases)]
                if (actual["outputs"] != expected or actual["encoder_calls"] != len(cases)
                        or actual["head_digest"] != provenance["numeric_head_digest"]
                        or actual["compatibility_digest"] != provenance["expected_contract_digest"]
                        or actual["authority"] != "DENY_ALL" or not actual["candidate_only"]
                        or actual["final_use_fence"] != "held_through_forward_and_validation"):
                    raise RuntimeError("cold-loaded full outputs, bindings, entries or fence differ")
                if {x["case"] for x in actual["rejections"]} != {
                        "action_order", "encoder", "generation", "payload_bytes"}:
                    raise RuntimeError("existing semantic/payload rejection checks were not all observed")
                if len({prepared["pid"], issued["issuer_pid"], actual["pid"]}) != 3:
                    raise RuntimeError("publication, issuer and cold consumer were not separate processes")
                result.update(encoder_calls=actual["encoder_calls"], exact_full_outputs=len(expected),
                              head_digest=actual["head_digest"], contract_digest=actual["compatibility_digest"],
                              semantic_and_payload_rejections=actual["rejections"])
                run("replay_after_process_restart", command, False, True)
                run("missing_grant", command[:-1] + [runtime / "absent-grant.json"], False, True)
                fifo = runtime / "no-writer.fifo"
                os.mkfifo(fifo, 0o600)
                run("fifo_trust", command[:4] + [fifo, command[5]], False, True)
                run("fifo_grant", command[:5] + [fifo], False, True)
                run("fifo_input", command[:3] + [fifo] + command[4:], False, True)
                link = runtime / "trust-link.json"
                link.symlink_to(authority / "trust.json")
                run("symlink_trust", command[:4] + [link, command[5]], False, True)
                run("directory_trust", command[:4] + [runtime, command[5]], False, True)
                large = runtime / "oversized-trust.json"
                large.write_bytes(b" " * 65_537)
                run("oversized_trust", command[:4] + [large, command[5]], False, True)
            run("old_unfenced_resume_rejected", [probe, "resume", owner, fixture], False, True)
        rejected = [row for row in records if row["exit_code"] != 0]
        if len(rejected) != 16 or len(records) != 28:
            raise RuntimeError("qualification invocation or negative-control count differs")
        result.update(status="pass", existing_fence_tests_passed=4,
                      process_invocations=27, rejected_invocations=16,
                      rejected_invocations_encoder_calls=0)
    except Exception as error:
        result.update(status="fail", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        result.update(private_runtime_removed=runtime is None or not runtime.exists(),
                      complete_wall_ns=time.perf_counter_ns() - start)
        save(out / "RESULT.json", result)
    print(json.dumps({"status": result["status"], "result": str(out / "RESULT.json"),
                      "native_forward_cases": result["exact_full_outputs"],
                      "rejected_invocations": result["rejected_invocations"]}))


if __name__ == "__main__":
    main()
