"""Six fixed real-weight canonical laws; reuse original preparation and identity passes."""
import time
import torch
from rescore_arrays import need, pin
from path_comparison_study import prepare as original_prepare, identity_pass, CONTEXTS
from single_path_support import ORDER, CAPS
from single_law_graph import new_law_work, NETWORK_CAPS
from single_law_complete import enumerate_law
from single_law_compare import compare_saved30, new_compare_work

OUTPUT_NAMES = tuple("LAW_" + name + "_P" + str(i) + ".json" for name in ORDER for i in (0, 1))
MAX_GROUPS = 6


def new_record():
    return dict(schema="hepta.canonical-single-path-law.study.v1",
        prepared=False, completed=False, passed=False, first_error=None, final_errors=[],
        groups=[], decode=dict(archives=[], members=0, reserved_bytes=0, returned_bytes=0),
        identity_reserved=0, identity_returned=0, identities={}, public_before=[], public_after=[],
        public_copy_bytes=0, public_hash_bytes=0, data_join=None,
        saved30_work=None, saved30=None, network_totals=None, auxiliary_totals=None,
        new_training_updates=0, new_reverse_calls=0, new_full_tree_calls=0, new_exp=0,
        new_log=0, new_CE=0, new_LP=0, new_random_draws=0,
        original_strict_comparison=dict(passed=8, cases=30, modified=False),
        original_hard_gates=None, actual_NDU_value=None, physical_budget_pass=None,
        decoder_equivalence=None, root_ticket_uniformity=None,
        scope="Two already observed training inputs; new selected-path arithmetic law only.")


def prepare(raw, inputs, record, fixed):
    prepared = original_prepare(raw, inputs, record)
    need(record["public_before"] == fixed["contexts"]
         and fixed["case_order"] == [g["policy"] + "/" + str(g["identity"]) for g in record["groups"]],
         "same_predeclared_public_inputs")
    record["groups"] = [dict(policy=g["policy"], index=g["index"], identity=g["identity"],
        status="not_run", law=None, work=None, error=None, artifact=OUTPUT_NAMES[i])
        for i, g in enumerate(record["groups"])]
    need(len(record["groups"]) == MAX_GROUPS, "six_fixed_canonical_groups")
    return prepared


def totals(record):
    calls = [g["work"] for g in record["groups"] if g["work"] is not None]
    result = {phase: {k: sum(w[phase][k] for w in calls) for k in CAPS}
              for phase in ("network_reserved", "network_attempted", "network_returned")}
    result["calls_started"] = sum(w["calls_started"] for w in calls)
    result["calls_returned"] = sum(w["calls_returned"] for w in calls)
    result["network_events"] = sum(w["network_events"] for w in calls)
    need(result["calls_started"] <= 1920 and all(
        result["network_reserved"][k] <= MAX_GROUPS * cap for k, cap in NETWORK_CAPS.items()),
        "six_law_total_reservations")
    return result


@torch.no_grad()
def run(prepared, saved, deadline, record):
    models, publics, _ = prepared
    try:
        identity_pass(prepared, record, "before")
        for position, group in enumerate(record["groups"]):
            need(time.monotonic() < deadline and position < MAX_GROUPS,
                 "canonical_law_deadline")
            group["status"], group["work"] = "started", new_law_work()
            try:
                group["law"] = enumerate_law(models, publics[position % 2], group["policy"],
                                            work=group["work"], deadline=deadline)
                need(group["work"]["completed"] is True and group["work"]["first_error"] is None,
                     "complete_canonical_law")
                group["status"] = "law_complete"
            except BaseException as error:
                group["status"] = "failed"
                group["error"] = dict(type=type(error).__name__, message=str(error)[:2000])
                raise
        record["saved30_work"] = new_compare_work()
        record["saved30"] = compare_saved30(record["groups"], saved,
                                           work=record["saved30_work"], deadline=deadline)
        record["completed"] = True
    except BaseException as error:
        if record["first_error"] is None:
            record["first_error"] = dict(type=type(error).__name__, message=str(error)[:2000])
    finally:
        try:
            identity_pass(prepared, record, "after")
        except BaseException as error:
            record["final_errors"].append(dict(type=type(error).__name__, message=str(error)[:2000]))
        for position, public in enumerate(publics):
            try:
                need(record["public_hash_bytes"] + 1024 <= 4096, "two_public_hash_passes")
                record["public_hash_bytes"] += 1024
                row = dict(index=CONTEXTS[position][0], identity=CONTEXTS[position][1],
                           pin=pin(public.detach().numpy()))
                record["public_after"].append(row)
                need(row == record["public_before"][position], "public_tensor_unchanged")
            except BaseException as error:
                record["final_errors"].append(dict(type=type(error).__name__, message=str(error)[:2000]))
    record["network_totals"] = totals(record)
    works = [g["work"] for g in record["groups"] if g["work"] is not None]
    record["auxiliary_totals"] = {
        phase: {k: sum(w[phase][k] for w in works) for k in new_law_work()[phase]}
        for phase in ("aux_attempted", "aux_returned")}
    record["auxiliary_totals"]["failure_snapshot_reserved_integer_ops"] = sum(
        w.get("failure_snapshot_work", {}).get("integer_ops_reserved", 0) for w in works)
    record["passed"] = (record["completed"] and record["first_error"] is None
        and not record["final_errors"] and len(works) == MAX_GROUPS
        and all(g["status"] == "law_complete" and g["work"]["completed"] for g in record["groups"])
        and record["identity_reserved"] == record["identity_returned"] == 719184
        and record["public_copy_bytes"] == 2048 and record["public_hash_bytes"] == 4096
        and record["public_before"] == record["public_after"]
        and record["saved30_work"]["completed"]
        and record["saved30"]["selected_observed_fields_equal"] == 30)
    return record


def group_payload(group):
    need(group["artifact"] in OUTPUT_NAMES, "fixed_canonical_artifact_name")
    return dict(schema="hepta.canonical-single-path-law.group.v1",
        policy=group["policy"], index=group["index"], identity=group["identity"],
        status=group["status"], error=group["error"], law=group["law"], work=group["work"],
        old_full_tree_result_unchanged=True, original_hard_gate_transfer=None)


def summary(record):
    keys = ("schema", "prepared", "completed", "passed", "first_error", "final_errors",
        "identity_reserved", "identity_returned", "identities", "public_before", "public_after",
        "public_copy_bytes", "public_hash_bytes", "data_join", "network_totals", "auxiliary_totals",
        "new_training_updates", "new_reverse_calls", "new_full_tree_calls", "new_exp", "new_log",
        "new_CE", "new_LP", "new_random_draws", "original_strict_comparison",
        "original_hard_gates", "actual_NDU_value", "physical_budget_pass",
        "decoder_equivalence", "root_ticket_uniformity", "scope")
    result = {key: record[key] for key in keys}
    result["decode"] = {key: record["decode"][key] for key in
                        ("members", "reserved_bytes", "returned_bytes")}
    result["decode"]["archives"] = len(record["decode"]["archives"])
    result["groups"] = [dict(policy=g["policy"], index=g["index"], identity=g["identity"],
        status=g["status"], error=g["error"], artifact=g["artifact"],
        positive_leaves=None if g["work"] is None else g["work"]["positive_mass_leaves"],
        calls_started=0 if g["work"] is None else g["work"]["calls_started"])
        for g in record["groups"]]
    result["saved30"] = None if record["saved30"] is None else {
        k: v for k, v in record["saved30"].items() if k != "rows"}
    result["saved30_work"] = None if record["saved30_work"] is None else {
        k: v for k, v in record["saved30_work"].items() if k != "rows"}
    return result
