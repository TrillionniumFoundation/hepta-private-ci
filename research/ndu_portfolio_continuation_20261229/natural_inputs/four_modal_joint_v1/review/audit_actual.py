"""Read-only checks of existing public qualification artifacts; no model imports."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

AXES = ("dense_macs", "neural_calls", "events", "output_bytes")
KINDS = ("text", "image", "speech", "video")
LIMITS = (32, 2, 2, 8)
COSTS = {
    ("text", "initialize"): (1048576, 1, 64, 0), ("text", "advance"): (16384, 1, 1, 0),
    ("text", "readout"): (0, 0, 0, 1), ("image", "initialize"): (254464, 1, 28, 0),
    ("image", "readout"): (58368, 1, 0, 3136), ("speech", "initialize"): (655360, 1, 64, 0),
    ("speech", "readout"): (270336, 1, 0, 16384), ("video", "initialize"): (729088, 1, 256, 0),
    ("video", "advance"): (182272, 1, 64, 0), ("video", "readout"): (229376, 1, 0, 12288),
}
FULL = (4726272, 28, 619, 68688)
PREFIX = (3673600, 10, 477, 44098)
SUFFIX = (1052672, 18, 142, 24590)
SCIENCE_SHA = "1f5b0bc7635cbaa351f1bd936c489d1938aebf114d2917446dfeb2a68c6fb8c5"
RUN_SHA = "b3ada7e397e8ad75a7b8636f36e552a44174198b8e19f332a8f05d66d7b47dc9"
CANONICAL = "research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_joint_v1"
NEGATIVES = {
    "duplicate_setup", "premature_close", "duplicate_batch", "duplicate_operation",
    "missing_portfolio_member", "wrong_video_binding", "single_member_admit", "single_member_restore",
    "six_ticket_batch", "duplicate_member", "wrong_coordinator_order", "physical_budget_overflow",
    "different_controller_binding", "required_video_missing", "stale_controller_epoch", "stale_video_epoch",
    "terminal_dispatch", "repeat_close", "setup_after_close",
}


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read(path, maximum=4 * 1024 * 1024):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= maximum:
        raise ValueError("bounded regular public artifact required: " + str(path))
    return path.read_bytes()


def load(path):
    return json.loads(read(path))


def action(kind, index):
    return "initialize" if index == 0 else ("advance" if kind in ("text", "video") and index % 2 == 0 else "readout")


def stage_cost(progress):
    return tuple(sum(COSTS[k, action(k, s)][a] for k, p in zip(KINDS, progress) for s in range(p)) for a in range(4))


def meter(rows):
    return tuple(sum(v[a] for v in rows.values()) for a in AXES[:3])


def check_owner(view, progress, closed, epoch):
    spent = stage_cost(progress)
    operations = view["operations"]
    expected_operations = 1 + max(progress) + sum(progress) + int(closed)
    assert view["run"]["initial"] == dict(zip(AXES, FULL))
    assert view["run"]["remaining"] == dict(zip(AXES, (a-b for a,b in zip(FULL, spent))))
    assert view["run"]["used_operations"] == len(operations) == expected_operations
    assert len(view["processes"]) == 5
    assert {r["process_id"] for r in view["processes"]} == {"controller", *KINDS}
    assert {r["epoch"] for r in view["processes"]} == {epoch}
    assert all(r["pending_operation"] is None for r in view["processes"])
    if closed:
        assert all(r["status"] == "stopped" for r in view["processes"])
    charges = [0, 0, 0, 0]
    for kind, p in zip(KINDS, progress):
        rows = [r for r in operations if r["process_id"] == kind]
        assert Counter(r["ticket"]["action"] for r in rows) == Counter(action(kind, i) for i in range(p))
        for row in rows:
            cost = row["ticket"]["cost"]
            assert cost == dict(zip(AXES, COSTS[kind, row["ticket"]["action"]]))
            for i, a in enumerate(AXES):
                charges[i] += cost[a]
    controls = [r for r in operations if r["process_id"] == "controller"]
    assert len(controls) == 1 + max(progress) + int(closed)
    assert all(not any(r["ticket"]["cost"].values()) for r in controls)
    assert tuple(charges) == spent
    return dict(progress=list(progress), actual_operations=len(operations), spent=list(spent), epoch=epoch)


def check_admissions(rows, epoch, first, stop):
    observed = Counter()
    for row in rows:
        index = int(row["batch_id"].rsplit("-", 1)[1])
        assert first <= index < stop and row["epoch"] == epoch
        names = [k for k,m in zip(KINDS,LIMITS) if index < m]
        following = [min(index+1,m) for m in LIMITS]
        assert row["members"] == ["controller", *names] and row["ticket_count"] == 1 + len(names)
        assert row["used_operations"] == 2 + index + sum(following)
        assert row["remaining"] == dict(zip(AXES, (a-b for a,b in zip(FULL,stage_cost(following)))))
        assert row["kind"] in names
        observed[row["kind"]] += 1
    expected = Counter()
    for i in range(first,stop):
        for k,m in zip(KINDS,LIMITS):
            if i < m:
                expected[k] += COSTS[k,action(k,i)][1]
    assert observed == expected
    return dict(actual_neural_admissions=len(rows), by_kind=dict(observed), epoch=epoch)


def audit(args):
    root = args.public_review
    qraw = read(root/"results/QUALIFICATION.json")
    assert identity(qraw)["sha256"] == args.qualification_sha256
    q = json.loads(qraw)
    assert q["schema"] == "hepta.four-functional-joint-qualification.v1" and q["passed"] is True
    assert q["source_freeze_sha256"] == SCIENCE_SHA
    receipt = load(root/"RUN_RECEIPT.json")
    assert receipt["run_freeze"]["sha256"] == RUN_SHA
    assert receipt["scientific_passed"] is True and receipt["scientific_exit_code"] == 0
    assert receipt["scientific_timeout"] is False and receipt["scientific_launch_count"] == 1
    assert receipt["sources_unchanged"] is True and receipt["inputs_unchanged"] is True
    assert receipt["process_tree_quiescent_before_artifact_io"] is True
    assert receipt["supervision"]["complete_tree_quiescent"] is True
    assert receipt["supervision"]["passed"] is True and receipt["supervision"]["cleanup"]["complete"] is True
    assert receipt["inherited_per_process_rlimit_as"] == [2147483648,2147483648]
    assert 1 <= len(receipt["affinity"]) <= 2 and receipt["scientific_deadline_seconds"] == 240
    assert q["native_invocations"] == receipt["native_ndu_invocations"] == 0
    assert q["training_updates"] == receipt["training_updates"] == 0
    source_rows = receipt["source_before"]
    assert len(source_rows) == 48 and len(receipt["input_before"]) == 15
    for rel, expected in source_rows.items():
        assert identity(read(root/"sources"/rel)) == expected
    frozen_raw = read(root/"sources"/CANONICAL/"SOURCE_FREEZE_V1.json")
    assert identity(frozen_raw)["sha256"] == SCIENCE_SHA
    frozen = json.loads(frozen_raw)["files"]
    assert len(frozen) == 40
    for directory in ("", "crash", "resume"):
        assert load(root/"results"/directory/"SOURCE_BEFORE.json") == frozen
        if directory != "crash":
            assert load(root/"results"/directory/"SOURCE_AFTER.json") == frozen
    assert not (root/"results/crash/SOURCE_AFTER.json").exists()
    assert not (root/"results/crash/ENTRY_RECEIPT.json").exists()
    assert not list((root/"results").rglob("FAILED.json"))
    assert sum(r["identity"]["bytes"] for r in receipt["input_before"].values()) == 1605515
    normal, crash, resumed = q["normal"], q["crash"], q["resumed"]
    assert normal == load(root/"results/NORMAL_RESULT.json")
    assert crash == load(root/"results/crash/CRASH_BOUNDARY.json")
    assert resumed == load(root/"results/resume/RESUME_RESULT.json")
    assert meter(q["reference_meter"]) == meter(normal["meter"]) == FULL[:3]
    assert meter(crash["meter"]) == PREFIX[:3] and meter(resumed["meter"]) == SUFFIX[:3]
    assert q["combined_physical_work"] == dict(zip(AXES[:3],(3*n for n in FULL[:3])))
    assert q["full_physical_paths"] == 3 and q["total_original_logical_outputs_across_three_paths"] == 3*FULL[3]
    owners = [check_owner(normal["owner"],LIMITS,True,0),
              check_owner(crash["owner"],(4,2,2,4),False,0),
              check_owner(resumed["owner"],LIMITS,True,1)]
    admissions = [check_admissions(normal["admission_observations"],0,0,32),
                  check_admissions(crash["admission_observations"],0,0,4),
                  check_admissions(resumed["admission_observations"],1,4,32)]
    assert crash["exit_code"] == q["child_runs"]["crash"]["exit_code"] == 73
    assert q["child_runs"]["resume"]["exit_code"] == 0
    assert crash["local_controller_round"] == 3 and crash["local_pending"] is True
    assert crash["bridge_returned"] is False and crash["tensor_snapshot_written"] is False
    assert crash["committed_controller"]["round"] == 4
    assert crash["committed_controller"]["progress"] == [4,2,2,4]
    assert len({q["parent_pid"],crash["pid"],resumed["pid"]}) == 3
    assert {r["epoch"] for r in resumed["restored_frontiers"]} == {1}
    assert len(resumed["restored_frontiers"]) == 5
    assert set(resumed["raw_files_absent"]) == {"old/text.tokens.u8","old/image.pixels.u8",
        "old/speech.pcm.s16le","old/speech.valid.u32le","video/video.context.u8"}
    assert normal["raw_attempts"] == normal["raw_returns"] == dict.fromkeys(KINDS,2)
    assert crash["raw_attempts"] == crash["raw_returns"] == dict.fromkeys(KINDS,1)
    assert resumed["raw_attempts"] == resumed["raw_returns"] == resumed["forbidden_raw_attempts"] == dict.fromkeys(KINDS,0)
    assert all(q["model_payloads_bitwise_equal"].values()) and set(q["model_payloads_bitwise_equal"]) == set(KINDS)
    for flag in ("semantic_controller_equal","emitted_suffix_bitwise_equal","accounting_equal","global_rng_unchanged","parameters_unchanged"):
        assert q[flag] is True
    errors = normal["old_reference_comparison"]["max_abs_errors"]
    assert normal["old_reference_comparison"]["passed"] is True
    assert all(x <= 1e-6 for x in [*errors.values(),*normal["video_reference_errors"].values()])
    assert all(normal["old_reference_comparison"]["exact_equalities"].values())
    assert {r["kind"] for r in resumed["replays"]} == {"text","video"}
    assert sum(r["logical_bytes"] for r in resumed["replays"]) == 12289
    assert all(r["acknowledged_once"] is True and r["repeat_ack"] is False for r in resumed["replays"])
    assert resumed["storage_before"]["retained_bytes"]-resumed["storage_after_replay"]["retained_bytes"] == resumed["reclaimed_serialized_outbox_bytes"]
    assert q["original_quality_results_unchanged"] is True and q["replays_are_not_new_output"] is True
    assert q["rejection_count"] == 19 and len(q["rejections"]) == 19
    assert {r["name"] for r in q["rejections"]} == NEGATIVES
    assert all(r["rejected"] is True and r["unchanged"] is True for r in q["rejections"])
    rows = [json.loads(line) for line in read(root/"results/RESULTS.partial.jsonl").splitlines()]
    assert [r["stage"] for r in rows] == ["old_reference_saved","video_reference_saved","normal_states_saved","normal_checked","crash_process_exit","resume_process_exit","fresh_semantic_comparison"]
    assert rows[3]["value"] == normal and rows[4]["value"] == q["child_runs"]["crash"] and rows[5]["value"] == q["child_runs"]["resume"]
    assert rows[6]["value"]["combined_physical_work"] == q["combined_physical_work"]
    refusals = [json.loads(line) for f in ("REJECTIONS.partial.jsonl","resume/REJECTIONS.partial.jsonl") for line in read(root/"results"/f).splitlines()]
    assert len(refusals) == 19 and {r["name"] for r in refusals} == NEGATIVES
    for flag in ("common_semantic_context_claim","ndu_optimality_claim","external_delivery_acknowledged","controller_byte_identity_equal_claim"):
        assert q[flag] is False
    return dict(schema="hepta.four-functional-joint-actual-public-audit.v1",passed=True,
        qualification=identity(qraw),run_receipt=identity(read(root/"RUN_RECEIPT.json")),
        checked_science_sources=40,checked_packet_sources=48,private_input_identities=15,
        owners=owners,admissions=admissions,physical_paths=3,total_macs=3*FULL[0],
        total_neural_calls=3*FULL[1],total_events=3*FULL[2],logical_new_output_bytes=3*FULL[3],
        partial_records=len(rows),refusals=len(refusals),intentional_exit=73,
        direct_reference_max_abs_errors=dict(old=errors,video=normal["video_reference_errors"]),
        actual_scientific_seconds=receipt["scientific_seconds"],actual_affinity=receipt["affinity"],
        memory_observation=receipt["whole_tree_memory_enforcement"],
        model_or_native_reexecution=False,private_tensor_read=False,
        limitations=["functional32round, not H36 single-action optimality",
                    "four independent requests, not a shared semantic context",
                    "local outbox replay, not external exactly-once delivery",
                    "frozen checkpoint quality results are unchanged"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--public-review",type=Path,required=True)
    parser.add_argument("--qualification-sha256",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    result=audit(args)
    with args.output.open("x") as stream:
        json.dump(result,stream,indent=2,sort_keys=True,allow_nan=False);stream.write("\n")
    print(json.dumps(dict(passed=True,output=str(args.output),identity=identity(args.output.read_bytes()))))


if __name__ == "__main__":
    main()
