"""Fixed artificial chain cases; no runtime, model, dataset, or optimizer invocation."""
import copy
from chain_records import ARMS, SEEDS
from qualification_chain_fixtures import Fixture, digest, refused
CASES = (
    "empty_denominators", "release_requires_all56", "E_before_release", "release_once",
    "generation_order_once", "gen2_old_parent", "gen2_json_alias", "gen2_missing_reload",
    "gen2_wrong_payload_reload", "fixed_qk_changed", "shared_profile_changed",
    "scope_cannot_enter_head", "accept_without_next_use", "next_use_wrong_head",
    "next_use_postcommit_stale", "next_use_axis_mismatch", "reused_operation",
    "validation_missing_chunk", "validation_reordered", "validation_labels_changed",
    "false_numeric_accept", "false_numeric_reject", "unchanged_numbers_false_accept",
    "frozen_false_accept", "not_started_contains_work", "unknown_blocks_future",
    "confirmed_failure_retains_parent", "rejected_candidate_cannot_E",
    "three_equal_heads_three_actual_slots", "reused_E_receipt", "missing_seed_no_mean",
    "two_generation_eight_seed_positive", "all56_E_keep_failure_denominators",
    "no_selection_after_E", "foreign_or_boolean_seed", "gen2_unknown_before_reload",
    "failed_receipt_reused_across_units", "failed_operation_reused_as_success",
)

LATEST = None

def run_case(name):
    global LATEST
    assert name in CASES
    f, arm, seed = Fixture(name), "hia_local", SEEDS[0]
    LATEST = f
    if name == "empty_denominators":
        result = f.ledger.summary()
        assert result["planned_units"] == 56 and result["closed_generations"] == 0
        assert all(a["gains"]["complete_seeds"] == 0 and a["gains"]["mean_gain01"] is None
                   for a in result["arms"].values())
    elif name == "release_requires_all56":
        for a in ARMS:
            for s in SEEDS:
                for g in (1, 2):
                    if (a, s, g) != (ARMS[-1], SEEDS[-1], 2):
                        f.close(a, s, g, f.record(a, s, g, "FAILED_NO_CANDIDATE"))
        refused(f, f.release, "all 56 planned units")
    elif name == "E_before_release":
        refused(f, lambda: f.e("frozen", seed, 0), "E is unavailable")
    elif name == "release_once":
        f.fill_failures(); f.release()
        refused(f, f.release, "exactly once")
        assert f.ledger.summary()["closed_generations"] == 112
    elif name == "generation_order_once":
        refused(f, lambda: f.close(arm, seed, 2), "original generation order")
        f.close(arm, seed, 1)
        refused(f, lambda: f.close(arm, seed, 1), "original generation order")
    elif name in {"gen2_old_parent", "gen2_json_alias", "gen2_missing_reload",
                  "gen2_wrong_payload_reload"}:
        f.close(arm, seed, 1); r = f.record(arm, seed, 2)
        if name == "gen2_old_parent":
            r["parent"] = copy.deepcopy(f.heads[(seed, 0)])
            message = "actual previously retained full head"
        elif name == "gen2_json_alias":
            r["parent"]["json_sha256"] = digest("different-json-same-numbers")
            message = "actual previously retained full head"
        elif name == "gen2_missing_reload":
            r["parent_load"] = None
            message = "generation2 requires a new actual"
        else:
            r["parent_load"]["head_json_sha256"] = f.heads[(seed, 0)]["json_sha256"]
            message = "loaded original full payload differs"
        refused(f, lambda: f.close(arm, seed, 2, r), message)
    elif name in {"fixed_qk_changed", "shared_profile_changed", "scope_cannot_enter_head",
                  "accept_without_next_use", "next_use_wrong_head", "next_use_postcommit_stale",
                  "next_use_axis_mismatch", "reused_operation", "validation_missing_chunk",
                  "validation_reordered", "validation_labels_changed", "false_numeric_accept",
                  "false_numeric_reject", "unchanged_numbers_false_accept", "frozen_false_accept"}:
        r = f.record(arm, seed, 1)
        if name == "fixed_qk_changed":
            r["candidate"]["qk24_sha256"] = digest("different-qk")
            message = "fixed Q/K parameters changed"
        elif name == "shared_profile_changed":
            r["candidate"]["fixed_profile_sha256"] = digest("different-profile")
            message = "fixed profile changed"
        elif name == "scope_cannot_enter_head":
            r["candidate"]["scope_id"] = "scope/not-a-head-field"
            message = "complete head identity"
        elif name == "accept_without_next_use":
            r["next_use"] = None
            message = "accept requires original next-use"
        elif name == "next_use_wrong_head":
            r["next_use"]["head_json_sha256"] = r["parent"]["json_sha256"]
            message = "forward used different full head bytes"
        elif name == "next_use_postcommit_stale":
            r["next_use"]["current_after_sha256"] = digest("changed-CURRENT")
            message = "postcommit stale CURRENT"
        elif name == "next_use_axis_mismatch":
            r["next_use"]["predictions"][0]["committed_score_q24"] += 1
            message = "Reader and committed axis0 differ"
        elif name == "reused_operation":
            r["next_use"]["invocation_id"] = r["parent_evaluation"]["batches"][0]["invocation_id"]
            message = "duplicate operation within event"
        elif name == "validation_missing_chunk":
            r["parent_evaluation"]["batches"].pop()
            message = "original full frozen window order"
        elif name == "validation_reordered":
            r["candidate_evaluation"]["batches"][0]["predictions"].reverse()
            message = "original full frozen window order"
        elif name == "validation_labels_changed":
            for row in r["candidate_evaluation"]["labels"][:32]:
                row["target"] = 1 - row["target"]
                row["original_label"] = 2 if row["target"] else 3
            message = "labels or frozen evaluation identity changed"
        elif name == "false_numeric_accept":
            r["candidate_evaluation"] = f.evaluation(r["candidate"], "V1", 0)
            message = "accept requires strict gate"
        elif name == "false_numeric_reject":
            r["outcome"], r["next_use"] = "REJECT", None
            message = "rejection retains parent"
        elif name == "unchanged_numbers_false_accept":
            r["candidate"]["numeric49_sha256"] = r["parent"]["numeric49_sha256"]
            message = "changed actual numeric parameters"
        else:
            arm = "frozen"
            message = "one complete candidate"
        refused(f, lambda: f.close(arm, seed, 1, r), message)
    elif name == "not_started_contains_work":
        r = f.record(arm, seed, 1, "FAILED_NO_CANDIDATE")
        r["parent_evaluation"] = f.evaluation(r["parent"], "V1")
        refused(f, lambda: f.close(arm, seed, 1, r), "NOT_STARTED cannot contain scientific work")
    elif name == "unknown_blocks_future":
        r = f.record(arm, seed, 1, "FAILED_NO_CANDIDATE")
        r["failure_completion"] = "UNRESOLVED"
        r["failure_invocation_id"] = f.op()["invocation_id"]
        f.close(arm, seed, 1, r)
        refused(f, lambda: f.close(arm, seed, 2), "unresolved operation blocks new work")
        f.fill_failures(); f.release()
        refused(f, lambda: f.e(arm, seed, 0), "unresolved unit cannot dispatch")
        assert f.ledger.summary()["unresolved_units"] == 1
    elif name == "confirmed_failure_retains_parent":
        r = f.record(arm, seed, 1, "FAILED_NO_CANDIDATE")
        r["failure_completion"] = "CONFIRMED_FAILURE"
        r["failure_invocation_id"] = f.op()["invocation_id"]
        f.close(arm, seed, 1, r)
        f.fill_failures(); f.release()
        for slot in (0, 1, 2):
            f.e(arm, seed, slot)
        result = f.ledger.summary()["arms"][arm]
        assert result["double_accept_chains"] == 0 and result["gains"]["complete_seeds"] == 1
        assert result["gains"]["mean_gain01"] is None
    elif name == "rejected_candidate_cannot_E":
        r = f.record(arm, seed, 1, "REJECT")
        r["candidate_evaluation"] = f.evaluation(r["candidate"], "V1", 0)
        candidate = copy.deepcopy(r["candidate"])
        f.close(arm, seed, 1, r)
        f.fill_failures(); f.release(); f.e(arm, seed, 0)
        refused(f, lambda: f.e(arm, seed, 1, candidate), "unadopted candidate")
    elif name == "three_equal_heads_three_actual_slots":
        f.fill_failures(); f.release()
        for slot in (0, 1, 2):
            f.e("frozen", seed, slot)
        assert f.ledger.summary()["distinct_projected_operations"] == 15
        assert f.ledger.summary()["arms"]["frozen"]["double_accept_chains"] == 0
    elif name == "reused_E_receipt":
        f.fill_failures(); f.release()
        head = f.heads[(seed, 0)]
        first = f.evaluation(head, "E"); f.e(arm, seed, 0, head, first)
        second = f.evaluation(head, "E")
        second["batches"][0]["raw_receipt_sha256"] = first["batches"][0]["raw_receipt_sha256"]
        refused(f, lambda: f.e(arm, seed, 1, head, second), "original operation cannot be counted twice")
    elif name in {"missing_seed_no_mean", "two_generation_eight_seed_positive"}:
        for s in SEEDS:
            f.close(arm, s, 1); f.close(arm, s, 2)
        f.fill_failures(); f.release()
        for s in SEEDS[:-1] if name == "missing_seed_no_mean" else SEEDS:
            for slot in (0, 1, 2):
                f.e(arm, s, slot)
        result = f.ledger.summary()["arms"][arm]
        assert result["double_accept_chains"] == 8
        if name == "missing_seed_no_mean":
            assert result["gains"]["status"] == "INCOMPLETE"
            assert result["gains"]["complete_seeds"] == 7
            assert result["gains"]["missing_seeds"] == [SEEDS[-1]]
            assert result["gains"]["mean_gain01"] is result["gains"]["mean_gain12"] is None
            assert result["descriptive_chain_success"] is False
        else:
            assert result["gains"]["status"] == "COMPLETE_DESCRIPTIVE"
            assert result["gains"]["mean_gain01"] == {"numerator": 7, "denominator": 64}
            assert result["gains"]["mean_gain12"] == {"numerator": 5, "denominator": 64}
            assert result["descriptive_chain_success"] is True
            assert f.ledger.summary()["rsi_verified"] is False
    elif name == "all56_E_keep_failure_denominators":
        f.fill_failures(); f.release()
        for a in ARMS:
            for s in SEEDS:
                for slot in (0, 1, 2):
                    f.e(a, s, slot)
        summary = f.ledger.summary()
        assert summary["complete_E_units"] == 56 and summary["closed_generations"] == 112
        assert all(row["gains"]["status"] == "COMPLETE_DESCRIPTIVE" and
                   row["gains"]["mean_gain01"] == {"numerator": 0, "denominator": 1} and
                   row["double_accept_chains"] == 0 and not row["descriptive_chain_success"]
                   for row in summary["arms"].values())
        assert summary["actual_runtime_provenance_verified"] is summary["cost_limits_verified"] is False
    elif name == "no_selection_after_E":
        f.fill_failures(); f.release()
        refused(f, lambda: f.close(arm, seed, 1), "no selection or tuning after E")
    elif name == "foreign_or_boolean_seed":
        r = f.record(arm, seed, 1)
        refused(f, lambda: f.close(arm, True, 1, r), "fixed seed")
        refused(f, lambda: f.close(arm, 20261223109, 1, r), "fixed seed")
    elif name == "gen2_unknown_before_reload":
        f.close(arm, seed, 1)
        r = f.record(arm, seed, 2, "FAILED_NO_CANDIDATE")
        r["failure_completion"] = "UNRESOLVED"
        r["failure_invocation_id"] = f.op()["invocation_id"]
        f.close(arm, seed, 2, r)
        assert f.ledger.state(arm, seed)["blocked"] is True
        f.fill_failures(); f.release()
        refused(f, lambda: f.e(arm, seed, 0), "unresolved unit cannot dispatch")
    elif name in {"failed_receipt_reused_across_units", "failed_operation_reused_as_success"}:
        first = f.record(arm, seed, 1, "FAILED_NO_CANDIDATE")
        first["failure_completion"] = "CONFIRMED_FAILURE"
        first["failure_invocation_id"] = f.op()["invocation_id"]
        f.close(arm, seed, 1, first)
        other_seed = SEEDS[1]
        if name == "failed_receipt_reused_across_units":
            second = f.record(arm, other_seed, 1, "FAILED_NO_CANDIDATE")
            second["failure_completion"] = "CONFIRMED_FAILURE"
            second["failure_invocation_id"] = f.op()["invocation_id"]
            second["failure_receipt_sha256"] = first["failure_receipt_sha256"]
        else:
            second = f.record(arm, other_seed, 1)
            second["next_use"]["invocation_id"] = first["failure_invocation_id"]
        refused(f, lambda: f.close(arm, other_seed, 1, second),
                "original operation cannot be counted twice")
    else:
        raise AssertionError(name)
    return f.result()
