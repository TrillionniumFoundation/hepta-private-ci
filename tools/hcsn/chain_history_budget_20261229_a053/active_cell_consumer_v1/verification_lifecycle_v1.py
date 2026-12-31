"""Independent exact receipts, leases and SQLite lifecycle reconciliation."""
import copy
import json
import struct
from verification_codec_v1 import (
    array_record, canon, database, need, pin, read, sha, snapshot, state,
)
from verification_models_v1 import PHASE1, PHASE2

CASES1 = ("retained_fixture_and_prefix", "nonempty_edit", "F32_nonfinite", "F32_actual_norm",
          "software_evaluator", "stale_epoch_adopt", "no_improvement_adopt", "successful_adopt",
          "stale_parent_adopt", "stale_epoch_open", "stale_model_open", "new_active_lease")
CASES2 = ("cold_reopen", "forged_lease", "next_event_new_and_old", "rollback_dedupe",
          "revoked_new_lease", "finished_old_lease")
ROLE = "native-event-software-fixture"
CELL = "fixture-cell"
OLD = "fixture-lease"
NEW = "active-follow"


def counts(stem, solver):
    return dict(Stem_step_entries=stem, Stem_step_completed=stem,
                solver_entries=solver, solver_completed=solver)


def base_database(root, m):
    path = root/"retained-inputs/native-event-v1/actual/fixture/BASE_OWNER.sqlite"
    need(pin(path.read_bytes()) == dict(bytes=200704, sha256="d1ca15ad6ef064d417f559e7e95805b53656f27be613389d0cd7c6c8aa638f37"),
         "original untouched base database")
    data = database(path)
    r = data["rows"]
    need({t: len(v) for t, v in r.items()} == dict(models=1, cells=1, lineage=1, sessions=1, events=0),
         "fixed base row counts")
    need(r["models"] == [(m["ids"][0], m["core"], m["raw"][0], sha(m["raw"][0]), 0)]
         and r["cells"] == [(CELL, ROLE, 0, m["ids"][0])]
         and r["lineage"] == [(CELL, 0, m["ids"][0], "direct")], "fixed base original rows")
    raw_state = r["sessions"][0][5]
    sm, _ = state(raw_state, m["core"])
    need(r["sessions"] == [(OLD, CELL, 0, m["ids"][0], 0, raw_state, sha(raw_state), 0, None, 0)]
         and sm["cursor"] == 0 and sm["physical_time"] == 0.
         and (sm["receipt"], sm["receipt_cursor"]) == (0, -1), "fixed original initial lease")
    return data, raw_state


def receipt(root, m, item, path, session, seq, epoch, model_number):
    raw = (root/"actual-v1"/path).read_bytes()
    actual = json.loads(raw)
    call, returned = item["call"], item["returned"]
    x = bytes.fromhex(call["input"]["raw_hex"])
    elapsed = float(call["elapsed"])
    request = sha(x+str(((32,), elapsed)).encode())
    identity = m["ids"][model_number]
    meta = m["metadata"][model_number]
    result = dict(session=session, sequence=seq, epoch=epoch, model=identity,
                  core=m["core"], values=list(item["output"]))
    names = ["hidden_"+str(i) for i in range(64)]+["theta_"+str(i) for i in range(4)]
    names += ["receipt", "unknown_receipt", "bias"]
    expected = dict(
        schema=m["binding"]["schema"], producer_identity=m["producer"], producer=m["binding"],
        input=dict(schema="hepta.owner.immutable-numeric32-event.v1", dtype="<f8",
                   shape=[32], f64le_hex=x.hex()),
        event=dict(session=session, sequence=seq, request_sha256=request,
                   elapsed_f64le_hex=struct.pack("<d", elapsed).hex()),
        lease=dict(cell=CELL, epoch=epoch, model=identity, core=m["core"], runtime=m["runtime"],
                   encoder=meta["encoder"], backend="numpy", contract=meta["contract"],
                   exact_receipt=True, model_payload_sha256=sha(m["raw"][model_number])),
        features=dict(schema=m["binding"]["feature_schema"], dtype="<f8", shape=[71],
                      order=names, f64le_hex=returned["features"]["raw_hex"]),
        result=result,
        before=dict(state_npz_hex=item["before"].hex(), state_sha256=sha(item["before"])),
        after=dict(state_npz_hex=item["after"].hex(), state_sha256=sha(item["after"])))
    need(actual == expected and raw == canon(expected), "exact independently reconstructed native receipt")
    event = (session, seq, request, json.dumps(result, sort_keys=True, allow_nan=False), x, elapsed)
    return raw, event, (session, seq, raw, sha(raw))


def sorted_rows(data):
    out = copy.deepcopy(data)
    for table, rows in out["rows"].items():
        rows.sort(key=lambda r: r[:2] if table in ("lineage", "events", "native_events_v1") else r[:1])
    return out


def row_update(data, table, identity, changes):
    rows = data["rows"][table]
    matches = [i for i, row in enumerate(rows) if row[0] == identity]
    need(len(matches) == 1, "unique exact row update")
    row = list(rows[matches[0]])
    for key, value in changes.items():
        row[key] = value
    rows[matches[0]] = tuple(row)


def refusal(case, expected, profile, message):
    need(case["before"] == case["after"] == snapshot(expected), "refusal leaves every logical DB row unchanged")
    need(case["trace_before"] == case["trace_after"] == profile, "refusal has no Stem/solver call")
    need(case["error"] == dict(type="ValueError", message=message), "exact refusal boundary")


def lifecycle(root, m, base, decoded, solvers, callbacks):
    d1, d2 = root/"actual-v1"/PHASE1, root/"actual-v1"/PHASE2
    cases1 = {n: read(d1/("CASE_"+n+".json")) for n in CASES1}
    cases2 = {n: read(d2/("CASE_"+n+".json")) for n in CASES2}
    actual1, actual2 = database(d1/"AFTER_ACTIVATION.sqlite"), database(d2/"CONSUMPTION.sqlite")
    need(actual1["schemas"] == actual2["schemas"]
         and all(r in actual1["schemas"] for r in base["schemas"]), "original schema unchanged")
    extra = [r for r in actual1["schemas"] if r not in base["schemas"]]
    need(len(extra) == 4 and {r[1] for r in extra} == {
        "native_events_v1", "active_cell_leases_v1", "sqlite_autoindex_native_events_v1_1",
        "sqlite_autoindex_active_cell_leases_v1_1"}, "only two explicit extension tables and primary indexes")
    initial = copy.deepcopy(base)
    initial["schemas"] = actual1["schemas"]
    initial["rows"]["native_events_v1"] = []
    initial["rows"]["active_cell_leases_v1"] = []
    prefix = receipt(root, m, decoded[0], PHASE1+"/OLD_PREFIX_RECEIPT.json", OLD, 0, 0, 0)
    new_next = receipt(root, m, decoded[5], PHASE2+"/NEW_LEASE_NEXT_RECEIPT.json", NEW, 1, 1, 1)
    old_next = receipt(root, m, decoded[6], PHASE2+"/OLD_LEASE_NEXT_RECEIPT.json", OLD, 1, 0, 0)
    prefixed = copy.deepcopy(initial)
    prefixed["rows"]["events"] = [prefix[1]]
    prefixed["rows"]["native_events_v1"] = [prefix[2]]
    row_update(prefixed, "sessions", OLD, {4: 1, 5: decoded[0]["after"], 6: sha(decoded[0]["after"])})
    case = cases1["retained_fixture_and_prefix"]
    need(case["before"] == snapshot(initial) and case["after"] == snapshot(prefixed)
         and case["original_payload"] == pin(m["original_raw"]) and case["fixture_payload"] == pin(m["raw"][0])
         and case["base_database"] == pin((root/"retained-inputs/native-event-v1/actual/fixture/BASE_OWNER.sqlite").read_bytes())
         and case["prefix_receipt"] == pin(prefix[0]) and case["counts"] == counts(1, 0)
         and case["original_HIA_refusal"] == "model schema/runtime changed"
         and case["original_HIA_execution_qualified"] is False, "actual original prefix and retained input scope")
    case = cases1["nonempty_edit"]
    need(case["family"] == "PRED" and case["design"] == solvers[0][0]["design"]
         and case["targets"] == solvers[0][0]["targets"] and case["protected"] == solvers[0][0]["retained"]
         and case["max_norm"] == 1/8 and case["changed_indices"] == [[8, 70]]
         and case["parent_model"] == case["candidate_parent"] == m["ids"][0]
         and case["candidate_model"] == m["ids"][1] and case["core"] == m["core"]
         and case["candidate_payload"] == pin(m["raw"][1]) and case["counts"] == counts(1, 1),
         "nonempty edit binds actual real solver and published model")
    metrics = dict(solvers[0][1]["metrics"], stored_edit_error=0., stored_protect_error=0.,
                   stored_update_norm=1/16, stored_constraints_evaluated_on="materialized F32 candidate")
    need(case["metrics"] == metrics, "actual positive stored F32 metrics")
    for i, name in enumerate(("F32_nonfinite", "F32_actual_norm"), 1):
        case = cases1[name]
        message = ("nonfinite stored F32 candidate" if i == 1 else
                   "stored F32 candidate exceeds the declared update norm budget")
        need(case["target"] == (2.**129 if i == 1 else 1+3*2.**-25)
             and case["max_norm"] == (2.**130 if i == 1 else 1+7*2.**-26)
             and case["error"] == message and case["solver_return"] == solvers[i][1]
             and case["counts_before"] == counts(1, i) and case["counts_after"] == counts(1, i+1)
             and case["before"] == case["after"] == snapshot(prefixed)
             and case["original_model_unchanged"] is True,
             "storage rejection occurs after a genuine normal F64 solver return")
    case = cases1["software_evaluator"]
    need(case == dict(probes=2, observations=pin((d1/"EVALUATION_OBSERVATIONS.json").read_bytes()),
                      oracle="first PRED = actual parent score + 1/16; all other outputs retained",
                      natural_task_evidence=False, heldout_evidence=False, counts=counts(5, 3)),
         "predeclared software oracle scope")
    refusal(cases1["stale_epoch_adopt"], prefixed, counts(5, 3), "stale candidate base/epoch")
    refusal(cases1["no_improvement_adopt"], prefixed, counts(5, 3), "independent task/retention acceptance failed")
    adopted = copy.deepcopy(prefixed)
    adopted["rows"]["models"].append((m["ids"][1], m["core"], m["raw"][1], sha(m["raw"][1]), 0))
    row_update(adopted, "cells", CELL, {2: 1, 3: m["ids"][1]})
    adopted["rows"]["lineage"].append((CELL, 1, m["ids"][1], callbacks[1]["protocol"]))
    case = cases1["successful_adopt"]
    need(case["before"] == snapshot(prefixed) and case["after"] == snapshot(adopted)
         and case["active"] == dict(epoch=1, model=m["ids"][1], role=ROLE)
         and case["evaluator"] == callbacks[1] and case["counts"] == counts(5, 3),
         "actual original adopt changes head and lineage only")
    refusal(cases1["stale_parent_adopt"], adopted, counts(5, 3), "stale candidate base/epoch")
    for name in ("stale_epoch_open", "stale_model_open"):
        refusal(cases1[name], adopted, counts(5, 3), "stale expected active head")
    lease = dict(schema="hepta.owner.explicit-active-cell-lease.v1", consumer=m["consumer"],
                 producer_identity=m["producer"], session=NEW, cell=CELL, epoch=1,
                 model=m["ids"][1], core=m["core"], runtime=m["runtime"],
                 encoder=m["metadata"][1]["encoder"], backend="numpy", contract=m["metadata"][1]["contract"],
                 exact_receipt=True, model_payload_sha256=sha(m["raw"][1]), parent_session=OLD,
                 start_cursor=1, initial_state_sha256=sha(decoded[0]["after"]),
                 mode="continue-identical-core-contract", active_role=ROLE)
    lease_raw = canon(lease)
    need((d1/"ACTIVE_LEASE.json").read_bytes() == lease_raw
         and (d2/"RESTORED_ACTIVE_LEASE.json").read_bytes() == lease_raw, "exact active lease survives cold reopen")
    leased = copy.deepcopy(adopted)
    leased["rows"]["sessions"].append((NEW, CELL, 1, m["ids"][1], 1, decoded[0]["after"],
                                       sha(decoded[0]["after"]), 0, OLD, 1))
    leased["rows"]["active_cell_leases_v1"] = [(NEW, lease_raw, sha(lease_raw))]
    case = cases1["new_active_lease"]
    need(case["before"] == snapshot(adopted) and case["after"] == snapshot(leased)
         and case["lease"] == pin(lease_raw) and case["old_state"] == case["new_state"] == pin(decoded[0]["after"])
         and case["counts"] == counts(5, 3), "explicit new lease preserves complete same-core frontier")
    need(actual1 == sorted_rows(leased) and read(d1/"FINAL_DATABASE_SNAPSHOT.json") == snapshot(leased),
         "every exact phase1 DB row, payload and lineage")

    case = cases2["cold_reopen"]
    need(case["source_database"] == case["copied_database_before_open"] == pin((d1/"AFTER_ACTIVATION.sqlite").read_bytes())
         and case["lease"] == pin(lease_raw) and case["before"] == case["after"] == snapshot(leased)
         and case["prior_model1_payload"] == pin(m["raw"][1]) and case["counts"] == counts(0, 0)
         and case["constructor_cache_was_empty"] is True and case["fresh_child_process"] is True
         and case["crash_recovery"] is False, "cold process restores the exact committed lease")
    forged = copy.deepcopy(lease)
    forged["model"] = m["ids"][0]
    need((d2/"FORGED_LEASE_CONTROL.json").read_bytes() == canon(forged), "one explicit forged-model software control")
    refusal(cases2["forged_lease"], leased, counts(0, 0), "lease differs from the committed active snapshot")
    consumed = copy.deepcopy(leased)
    consumed["rows"]["events"].extend((new_next[1], old_next[1]))
    consumed["rows"]["native_events_v1"].extend((new_next[2], old_next[2]))
    row_update(consumed, "sessions", NEW, {4: 2, 5: decoded[5]["after"], 6: sha(decoded[5]["after"])})
    row_update(consumed, "sessions", OLD, {4: 2, 5: decoded[6]["after"], 6: sha(decoded[6]["after"])})
    case = cases2["next_event_new_and_old"]
    need(case["after"] == snapshot(consumed) and case["counts"] == counts(2, 0)
         and case["old_receipt"] == pin(old_next[0]) and case["new_receipt"] == pin(new_next[0])
         and case["old_model"] == m["ids"][0] and case["new_model"] == m["ids"][1]
         and case["old_PRED"] == decoded[6]["output"][8] and case["new_PRED"] == decoded[5]["output"][8]
         and case["difference"] == decoded[5]["output"][8]-decoded[6]["output"][8]
         and case["exact_difference_claim_deferred_to_independent_finite_dot_bounds"] is True,
         "old lease uses old model and new lease uses activated model")
    rollback = copy.deepcopy(consumed)
    row_update(rollback, "cells", CELL, {2: 2, 3: m["ids"][0]})
    rollback["rows"]["lineage"].append((CELL, 2, m["ids"][0], "rollback"))
    case = cases2["rollback_dedupe"]
    need(case["after"] == snapshot(rollback) and case["counts_before"] == case["counts_after"] == counts(2, 0)
         and case["active"] == dict(epoch=2, model=m["ids"][0], role=ROLE)
         and case["repeated_receipt"] == case["original_receipt"] == pin(new_next[0]),
         "head rollback does not retarget the existing new-model lease or recompute duplicate")
    revoked = copy.deepcopy(rollback)
    row_update(revoked, "models", m["ids"][1], {4: 1})
    refusal(cases2["revoked_new_lease"], revoked, counts(2, 0), "unknown or revoked model")
    finished = copy.deepcopy(revoked)
    row_update(finished, "sessions", OLD, {7: 1})
    refusal(cases2["finished_old_lease"], finished, counts(2, 0), "unknown or closed episode")
    need(actual2 == sorted_rows(finished) and read(d2/"FINAL_DATABASE_SNAPSHOT.json") == snapshot(finished),
         "every exact final DB row, three events, epochs, revocation and closure")
    return dict(model0=m["ids"][0], model1=m["ids"][1], lease=pin(lease_raw),
                phase1_database=pin((d1/"AFTER_ACTIVATION.sqlite").read_bytes()),
                phase2_database=pin((d2/"CONSUMPTION.sqlite").read_bytes()),
                receipts=dict(old_prefix=pin(prefix[0]), old_next=pin(old_next[0]), new_next=pin(new_next[0])),
                phase1_row_counts={t: len(rows) for t, rows in actual1["rows"].items()},
                phase2_row_counts={t: len(rows) for t, rows in actual2["rows"].items()},
                native_receipt_json_total_bytes=sum(len(x[0]) for x in (prefix, old_next, new_next)),
                software_case_groups=18, independent_task_quality=False,
                initial_mode_qualification=False, continued_mode_qualification=True)
