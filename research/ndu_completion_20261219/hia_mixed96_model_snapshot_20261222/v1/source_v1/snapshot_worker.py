"""One real-model copy transaction through one existing immutable Native lease."""
import time
STARTED = time.monotonic_ns()
DEADLINE = time.monotonic() + 2300
from hashlib import sha256
from pathlib import Path
import json
import os
import sys
import traceback

ROOT = Path("/home/qian-qi/.cache/ndu-hia-mixed96-model-snapshot-source-282018167c22-v1")
OUT = ROOT / "run_v1/transaction"
STAGE = "ndu-mixed96-model-snapshot-stage-282018167c22-v1"
COMMIT = "ndu-mixed96-model-snapshot-commit-282018167c22-v1"
RESTORE = "ndu-mixed96-model-snapshot-restore-282018167c22-v1"


def error_value(error):
    return {"type": type(error).__name__, "message": str(error),
            "code": getattr(error, "code", None), "traceback": traceback.format_exc()}


def main():
    from snapshot_inputs import (need, clock, enter, copy_state, finish_inputs, TREE)
    need(len(sys.argv) == 3, "model_copy_worker_arguments")
    need(set(os.environ) <= {"PATH", "LC_ALL", "TMPDIR"}
         and os.environ.get("PATH") == "/usr/bin:/bin"
         and os.environ.get("LC_ALL") == "C.UTF-8", "fixed_unselected_environment")
    OUT.mkdir(mode=0o700)
    context = owner = service = backend = lease = pair = fresh = None
    initial_cost_sequence = None
    before = after = None
    first = None
    cleanups, input_reads, checks = [], [], {}
    result = {"schema": "ndu.hia.mixed96-model-copy-transaction.v1", "passed": False,
              "first_error": None, "model_forward_calls": 0, "registered_Linear_MACs": 0,
              "floating_continuation_evaluated": False, "hardware_or_batch_CAS": False,
              "scientific_quality_adopted": False, "production_applied": False,
              "global_NDU_qualified": False, "native_calls": None, "lease_released": False,
              "admission_native_calls": None, "total_native_calls": None}
    def fail(error):
        nonlocal first
        row = error_value(error)
        if first is None:
            first = row
        else:
            cleanups.append(row)
    def save(name, value):
        from byte_inputs import write_json
        write_json(OUT / name, value)
    def try_save(name, value):
        try:
            save(name, value)
        except BaseException as error:
            fail(error)
    def check(name, value):
        checks[name] = value is True
        need(value is True, name)
    try:
        context = enter(sys.argv[1], sys.argv[2], DEADLINE)
        from byte_inputs import check_time
        from mixed_snapshot import load_pair, check_model, wire
        from isolated_lease_backend import IsolatedLeaseBackend, INSTALLATION
        from mixed_model_owner import MixedModelSnapshotOwner
        from fresh_admission import prepare
        spec = json.loads((ROOT / "MODEL_INPUTS.json").read_bytes())
        pair = load_pair(spec, DEADLINE, input_reads)
        save("MODEL_MAPPING.json", {k: v for k, v in pair.items() if k not in ("parent", "candidate")})
        copy_state(context, OUT / "state", DEADLINE)
        sys.path[:0] = [str(TREE), context["dependencies"]["z3_site"]]
        from hepta.hia_agent_service import HIAAgentService
        service = HIAAgentService(OUT / "state")
        check("actual_fixed_installation", service.identities == INSTALLATION)
        counts = {t: service.store.db.execute("SELECT count(*) FROM " + t).fetchone()[0]
                  for t in ("contexts", "slots", "versions", "leases")}
        check("new_copy_starts_without_slots_or_leases",
              counts == {"contexts": 5, "slots": 0, "versions": 0, "leases": 0})
        initial_cost_sequence = service.store.db.execute("SELECT COALESCE(max(sequence),0) FROM costs").fetchone()[0]
        fresh = prepare(service, pair, context["retained"], context["dependencies"],
                        OUT / "fresh_admission", DEADLINE)
        clock(DEADLINE)
        check("fresh_context_and_required_real_receipts", fresh["passed"] is True
              and fresh["normal_tool_calls_before_adoption"] == 8
              and fresh["proof_work"]["actual_builds"] == 2
              and fresh["proof_work"]["solver_queries"] == 5
              and fresh["evaluation_work"]["reference_cases"] == fresh["evaluation_work"]["native_calls"] == 2
              and fresh["evaluation_work"]["complete_raw_streams"] == 8)
        adopt = fresh["adopt_request"]
        save("ADOPTION_REQUEST.json", adopt)
        response = service.call("hia_adopt", adopt)
        save("ADOPTION.json", response)
        check("ordinary_unchanged_first_slot_adoption", response.get("status") == "completed"
              and response["result"]["current"] == {"generation": "1", "epoch": "1"}
              and response["result"]["active_artifact"] == adopt["candidate_artifact"])
        lease = service.acquire_slot(adopt["target_slot"])
        save("LEASE.json", lease)
        backend = IsolatedLeaseBackend(service, lease, fresh["context"])
        parent_ref = backend.put(pair["parent"], "ndu-isolated-complete-model", {
            "model_inputs": pair["model_inputs"], "role_table_ids": pair["role_table_ids"],
            "production_applied": False})
        owner = MixedModelSnapshotOwner(OUT / "model-owner.sqlite3", backend, pair)
        before = owner.initialize_model(parent_ref)
        save("INITIAL_HEAD.json", before)
        clock(DEADLINE)
        need(DEADLINE - time.monotonic() >= 1975, "full_192_call_reservation_before_stage")
        staged = owner.stage_model(STAGE, before)
        save("STAGE.json", staged)
        check("stage_keeps_complete_parent_active",
              staged["head"]["artifact"] == before["artifact"] and staged["head"]["generation"] == 0
              and owner.read(staged["head"]["artifact"]) == pair["parent"]
              and staged["cost"]["state"] == "await_decision" and len(backend.events) == 96)
        committed = owner.commit_model_copy(COMMIT, staged["head"])
        save("COMMIT.json", committed)
        check("commit_is_complete_candidate_copy",
              owner.read(committed["head"]["artifact"]) == pair["candidate"]
              and committed["head"]["generation"] == 1 and committed["head"]["epoch"] == 2
              and committed["cost"]["state"] == "await_decision" and len(backend.events) == 96)
        restored = owner.restore_model_copy(RESTORE, committed["head"])
        save("RESTORE.json", restored)
        after = owner.ready_snapshot()
        actual = owner.read(after["artifact"])
        check_model(actual, pair["original_identity"])
        check("restore_all_21_roles_and_119864_bytes",
              actual == pair["parent"] and after["generation"] == 2 and after["epoch"] == 3
              and after["pending_stage"] is None and after["candidate_artifact"] is None)
        replay = owner.stage_model(STAGE, before)
        check("completed_replay_returns_original_without_native", wire(replay) == wire(staged)
              and wire(owner.inspect()) == wire(after) and len(backend.events) == 192)
        for name, key, expected, code in (
            ("conflicting_key_rejected", STAGE, after, "E_WSP_REQUEST_CONFLICT"),
            ("stale_whole_parent_rejected", STAGE + "-stale", before, "E_WSP_STALE")):
            caught = None
            try:
                owner.stage_model(key, expected)
            except BaseException as error:
                caught = getattr(error, "code", None)
            check(name, caught == code and wire(owner.inspect()) == wire(after)
                  and len(backend.events) == 192)
        cost = owner.ledger.report(STAGE)
        check("all_192_calls_settled_under_same_lease", cost["state"] == "complete"
              and cost["reserved_call_slots"] == cost["dispatches"] == cost["completed"] == 192
              and len(cost["calls"]) == 192 and all(c["state"] == "complete" for c in cost["calls"])
              and len(backend.events) == 192 and all(e["returned"] for e in backend.events))
        check("exact_96_forward_and_96_inverse",
              [c["direction"] for c in cost["calls"]] == ["forward"] * 96 + ["inverse"] * 96
              and [c["index"] for c in cost["calls"]] == list(range(96)) * 2)
        released = service.release_slot(lease)
        save("RELEASE.json", released)
        check("same_lease_normally_released", released == {
            "released": True, "generation": lease["generation"], "artifact_retained": True})
        result["lease_released"] = True
        result["native_calls"] = 192
        result["admission_native_calls"] = fresh["evaluation_work"]["native_calls"]
        result["total_native_calls"] = 194
        result["fresh_admission"] = fresh
        result["native_measured_ns"] = str(sum(int(e["native_measured_ns"]) for e in backend.events))
        result["total_native_measured_ns"] = str(int(result["native_measured_ns"])
            + int(fresh["evaluation_work"]["native_measured_ns"]))
        result["code_slot_adopted_only_in_isolated_copy"] = True
        result["transaction_complete"] = True
        result["word_slots_per_direction"] = 96
        result["changed_words_by_selection"] = pair["changed_words_by_selection"]
        result["other_roles_unchanged"] = 19
        check_time(DEADLINE)
    except BaseException as error:
        fail(error)
    finally:
        if owner is not None:
            try:
                try_save("OWNER_FINAL.json", {"head": owner.inspect(),
                    "operations": [dict(r) for r in owner.db.execute("SELECT * FROM operations ORDER BY request_key")],
                    "transactions": [dict(r) for r in owner.db.execute("SELECT * FROM f64_transactions")],
                    "calls": [dict(r) for r in owner.db.execute("SELECT * FROM f64_calls ORDER BY sequence")]})
            except BaseException as error:
                fail(error)
        if backend is not None:
            try_save("NATIVE_OBSERVATIONS.json", backend.events)
        if service is not None:
            try:
                try_save("SERVICE_FINAL.json", {t: [dict(r) for r in service.store.db.execute("SELECT * FROM " + t)]
                    for t in ("slots", "versions", "leases")})
                try_save("SERVICE_NEW_COSTS.json", {"initial_sequence": initial_cost_sequence,
                    "records": [dict(r) for r in service.store.db.execute(
                        "SELECT * FROM costs WHERE sequence>? ORDER BY sequence",
                        (initial_cost_sequence if initial_cost_sequence is not None else -1,))],
                    "scope": "new ordinary tool costs; lease calls separately in word ledger and native observations"})
            except BaseException as error:
                fail(error)
        for name, resource in (("model_owner", owner), ("service", service)):
            if resource is not None:
                try:
                    resource.close()
                    result[name + "_closed"] = True
                except BaseException as error:
                    fail(error)
                    result[name + "_closed"] = False
        try_save("MODEL_INPUT_READS.json", input_reads)
        if context is not None:
            try:
                result["after_inputs"] = finish_inputs(context, sys.argv[1], DEADLINE)
            except BaseException as error:
                fail(error)
        result.update(first_error=first, cleanup_errors=cleanups, checks=checks,
                      elapsed_ns_before_result=time.monotonic_ns() - STARTED)
        result["passed"] = first is None and result.get("transaction_complete") is True
        try_save("RESULT.json", result)
    if first is not None or result["passed"] is not True:
        print(json.dumps({"passed": False, "first_error": first}), flush=True)
        return 1
    clock(DEADLINE)
    print(json.dumps({"passed": True, "native_calls": 192, "total_native_calls": 194, "model_forward_calls": 0,
                      "all_roles_restored": 21, "source_binding": sys.argv[1]}), flush=True)
    clock(DEADLINE)
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "source_v1"))
    raise SystemExit(main())
