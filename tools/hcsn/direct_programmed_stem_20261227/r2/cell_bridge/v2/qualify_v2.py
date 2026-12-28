"""Execute the real canonical CellOwner journal, local control and readonly recovery."""

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

Q = 1 << 24
MODULE = "tools.hcsn.direct_programmed_stem_20261227.r2."


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--executable", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    env = os.environ.copy()
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
    database = args.out / "provider.sqlite"
    results = []

    def invoke(name, command, payload=None, expected=0):
        r = subprocess.run(command, cwd=args.repo, env=env, text=True,
                           input=None if payload is None else json.dumps(payload) + "\n",
                           capture_output=True, timeout=90)
        (args.out / (name + ".stdout")).write_text(r.stdout)
        (args.out / (name + ".stderr")).write_text(r.stderr)
        assert r.returncode == expected, (name, r.returncode, r.stdout, r.stderr)
        if expected == 1:
            result = dict(expected_rejection=True, stderr=r.stderr)
        else:
            result = json.loads(r.stdout)
        (args.out / (name + ".json")).write_text(json.dumps(result, indent=2) + "\n")
        results.append(dict(name=name, exit_code=r.returncode))
        return result

    def initialize(scope, budget):
        return invoke("init-" + scope, ["python3", "-m", MODULE + "provider", "--db", str(database),
                      "--scope", scope, "--init", "--budget-q24", str(budget)])

    initial = initialize("owner-normal", 4 * Q)
    identity = initial["model_identity"]
    fault_init = initialize("owner-fault", 4 * Q)
    zero_init = initialize("owner-zero", 0)
    assert fault_init["model_identity"] == zero_init["model_identity"] == identity

    def configuration(scope, operation, revision, budget=4 * Q):
        t = time.monotonic_ns() // 1000
        return dict(provider_scope=scope, model_identity=identity, generation=1,
                    state_dir=str(args.out / scope), operation_id=operation,
                    monotonic_micros=t, deadline_micros=t + 240_000_000,
                    input_q24=[0, Q, round(.4 * Q), Q, Q // 4, budget],
                    allowed=[True, True, True], mode="run", expected_revision=revision,
                    provider_cwd=str(args.repo), provider_argv=["python3", "-m", MODULE +
                        "cell_bridge.v2.measure_provider", "--db", str(database), "--scope", scope, "--bridge"])

    def native(name, cfg, expected=0):
        path = args.out / (name + ".config.json")
        path.write_text(json.dumps(cfg, indent=2) + "\n")
        return invoke(name, [str(args.executable), str(path)], expected=expected)

    def verify_committed(result, expected_revision):
        assert result["status"] == "committed" and result["physical_calls"] == 1
        assert result["owner_revision"] == result["provider_revision"] == expected_revision
        r = result["receipt"]
        assert r["authority_granted"] is False and r["deadline_exceeded"] is False
        assert r["cost"]["model_latency_micros"] > 0 and r["cost"]["resident_bytes"] > 0
        assert r["cost"]["transient_allocation_bytes"] > 0 and r["cost"]["truncated_input_bytes"] == 0
        record = json.loads(Path(result["model_record"]).read_text())
        features = record["bridge_response"]["feature_vector_q24"]
        scores = [4 * features[i] for i in (8, 3, 4)]
        assert r["drive_q24"] == scores + [0, 0]
        assert [x["candidate"] for x in r["policy"]] == ["stop", "hold", "emit"]
        assert r["selected_candidate"] in {"stop", "hold", "emit"}
        assert r["prediction_q24"] == [0] * 5
        assert r["selected_candidate"] == ("stop", "hold", "emit")[max(range(3), key=lambda i: scores[i])]
        assert result["native_allocation_coverage_complete"] is False
        assert result["product_calibration_qualified"] is False

    a = configuration("owner-normal", "normal-1", 0)
    first = native("normal-first", a)
    verify_committed(first, 1)
    b = configuration("owner-normal", "normal-2", 1)
    second = native("normal-cold-next", b)
    verify_committed(second, 2)
    assert second["receipt"]["checkpoint_before"] == first["receipt"]["checkpoint_after"]
    replay = native("normal-committed-replay", b)
    assert replay["physical_calls"] == 0 and replay["receipt"] == second["receipt"]

    zero = native("zero-budget", configuration("owner-zero", "zero-1", 0, 0))
    verify_committed(zero, 1)
    assert zero["receipt"]["selected_candidate"] == "stop"

    f = configuration("owner-fault", "fault-1", 0)
    f["mode"] = "fault-after-record"
    failed = native("fault-process-exit", f, 73)
    assert failed["physical_calls"] == 1 and failed["owner_queue_cost_recorded"] is False
    retry = native("cold-pending-retry-refused", dict(f, mode="retry-pending"))
    assert retry["physical_calls"] == 0 and retry["second_dispatch_refused"]
    assert retry["owner_revision"] == 0 and retry["host_queue_age_micros"] is None
    record = json.loads(Path(failed["model_record"]).read_text())
    original = record["bridge_request"]
    lookup_cmd = ["python3", "-m", MODULE + "readback", "--db", str(database), "--scope", "owner-fault"]

    missing_db = args.out / "absent-readback.sqlite"
    missing = invoke("original-readback-absent", ["python3", "-m", MODULE + "readback", "--db", str(missing_db),
                     "--scope", "owner-fault"], original)
    assert missing == dict(found=False, executed=False) and not missing_db.exists()
    missing_path = args.out / "missing-lookup.json"
    missing_path.write_text(json.dumps(dict(requested=original, result=missing)))
    recovery = dict(f, mode="recover", readback_observation=str(missing_path))
    retained = native("missing-result-retains-pending", recovery)
    assert retained["status"] == "pending" and retained["retained_admission"] and retained["physical_calls"] == 0

    actual = invoke("original-readback-present", lookup_cmd, original)
    assert actual["found"] and actual["executed"] is False
    assert actual["original_response"] == record["bridge_response"]
    actual_path = args.out / "actual-lookup.json"
    actual_path.write_text(json.dumps(dict(requested=original, result=actual)))
    tampered = copy.deepcopy(actual)
    tampered["original_response"]["feature_vector_q24"][0] += 1
    tampered_path = args.out / "tampered-lookup.json"
    tampered_path.write_text(json.dumps(dict(requested=original, result=tampered)))
    native("changed-readback-rejected", dict(recovery, readback_observation=str(tampered_path)), 1)
    recovered = native("read-only-recovery", dict(recovery, readback_observation=str(actual_path)))
    assert recovered["status"] == "recovered-committed" and recovered["physical_calls"] == 0
    assert recovered["readback_reads"] == 2 and recovered["owner_revision"] == 1
    assert recovered["original_queue_cost_recovered"] is True
    assert recovered["receipt"]["cost"]["queue_age_micros"] == record["host_queue_age_micros"]
    assert recovered["receipt"]["drive_q24"] == record["observation"]["drive_q24"]
    assert recovered["receipt"]["cost"]["model_latency_micros"] == record["observation"]["latency_micros"]
    f["mode"] = "run"
    recovered_replay = native("recovered-committed-replay", f)
    assert recovered_replay["physical_calls"] == 0 and recovered_replay["receipt"] == recovered["receipt"]
    next_fault = native("recovered-stream-next", configuration("owner-fault", "fault-2", 1))
    verify_committed(next_fault, 2)

    conflict = copy.deepcopy(b)
    conflict["input_q24"][1] = 0
    native("same-operation-changed-input", conflict, 1)
    native("changed-owner-scope", dict(b, provider_scope="different-owner"), 1)

    rollback = args.out / "rollback-owner-copy"
    shutil.copytree(args.out / "owner-normal", rollback)
    journal = rollback / "owner.bin"
    journal.write_bytes(journal.read_bytes()[:40])
    rejected = native("witness-detects-journal-rollback", dict(b, state_dir=str(rollback)), 1)
    assert "AcknowledgedHistoryMissing" in rejected["stderr"]

    source_files = ["provider.py", "readback.py", "budget_features.py", "journal.py"]
    summary = dict(schema="hcsn.canonical-cell-owner-integration.v2", passed=True,
        canonical_source_commit="a09f6a410113eea200c5d4651d1c61d8dc7e0fea",
        model_identity=identity, physical_provider_executions=5, owner_commits=5,
        cold_owner_continuation=True, exact_committed_replay=True, actual_fault_process_exit=73,
        pending_second_dispatch_refused=True, read_only_recovery=True,
        exact_original_queue_cost_recovered_after_crash=True,
        missing_result_retains_pending=True, altered_original_result_rejected=True,
        independent_witness_detects_journal_rollback=True, zero_budget_cell_selects_stop=True,
        scope_and_operation_conflicts_rejected=True, authority_granted=False,
        action_activation_indices=dict(stop=0, hold=1, emit=2),
        explicit_zero_padding_indices=[3, 4], padding_is_legal_action=False,
        product_registration=False, product_calibration_qualified=False,
        full_native_allocation_coverage=False, all_crash_gaps_closed=False,
        executable_sha256=hashlib.sha256(args.executable.read_bytes()).hexdigest(),
        provider_sources={name: hashlib.sha256((args.repo / "tools/hcsn/direct_programmed_stem_20261227/r2" / name).read_bytes()).hexdigest()
                          for name in source_files}, runs=results)
    (args.out / "QUALIFICATION.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
