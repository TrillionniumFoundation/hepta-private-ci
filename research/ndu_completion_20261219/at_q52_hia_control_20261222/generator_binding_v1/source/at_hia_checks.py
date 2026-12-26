"""Eight argument rejections and a bounded join of the actual native path log."""
from at_hia_native import AtHiaBinding, ELF_PIN, MAX_BINDINGS, MAX_CALLS, arguments

CASES = (
    ("j_bool", True, 0, "hia_at_token_u64_domain"),
    ("ticket_bool", 0, True, "hia_at_ticket_u64_domain"),
    ("j_float", 0.0, 0, "hia_at_token_u64_domain"),
    ("ticket_float", 0, 0.0, "hia_at_ticket_u64_domain"),
    ("j_negative", -1, 0, "hia_at_token_u64_domain"),
    ("j_ten", 10, 0, "hia_at_token_u64_domain"),
    ("ticket_negative", 0, -1, "hia_at_ticket_u64_domain"),
    ("ticket_q52", 0, 1 << 52, "hia_at_ticket_u64_domain"),
)


def need(ok, why):
    if not ok:
        raise ValueError(why)


def new_record():
    return dict(schema="hepta.at-hia-generator.checks.v1", qualification=[],
        testsRun=0, passed_cases=0, failed_cases=0, qualification_complete=False,
        qualification_native_calls=0, audit_started=False, audit_completed=False,
        audit_rows=0, audit_comparison_slots_reserved=0, joined_bindings=[],
        joined_native_calls=[], first_error=None)


def qualify(record):
    need(type(record) is dict and record == new_record(), "fresh_hia_binding_checks")
    for name, j, ticket, expected in CASES:
        row = dict(name=name, returned_error=None, passed=False)
        record["qualification"].append(row); record["testsRun"] += 1
        try:
            arguments(j, ticket)
        except ValueError as error:
            row["returned_error"] = str(error)
            row["passed"] = str(error) == expected
        except BaseException as error:
            row["returned_error"] = type(error).__name__ + ":" + str(error)[:1000]
        if row["passed"]:
            record["passed_cases"] += 1
        else:
            record["failed_cases"] += 1
    record["qualification_complete"] = record["testsRun"] == record["passed_cases"] == 8
    need(record["qualification_complete"], "eight_hia_argument_rejections")
    return record


def audit(binding, study, record):
    need(type(binding) is AtHiaBinding and record["qualification_complete"]
         and not record["audit_started"], "one_typed_hia_study_audit")
    record["audit_started"] = True
    o = binding.obs
    try:
        need(study["passed"] is True and study["completed"] is True
             and len(study["calls"]) == 1107, "complete_unchanged_study_for_hia_join")
        need(o["bindings"] == MAX_BINDINGS and o["calls_started"] == o["calls_returned"]
             == o["calls_verified"] == len(o["calls"]) == MAX_CALLS
             and o["first_error"] is None and o["fallback_calls"] == 0,
             "exact_native_call_inventory")
        for call in study["calls"]:
            need(record["audit_rows"] < 1107, "hia_join_row_cap")
            record["audit_rows"] += 1
            record["audit_comparison_slots_reserved"] += 24
            control = call["work"]["at_control"]
            local = None if control is None else control.get("hia_native")
            if local is None:
                need(call["mode"] is None or (call["expected_error"] in
                     ("fixed_at_mode", "fixed_at_mean_root", "fixed_at_no_refiner_switch")
                     and call["returned"] is False), "only_original_nonbound_cases")
                continue
            need(local["binding_index"] == len(record["joined_bindings"])
                 and local["elf_sha256"] == ELF_PIN["sha256"]
                 and local["export"] == "at_q52_control", "exact_call_binding_sequence")
            record["joined_bindings"].append(call["index"])
            if not local["reached"]:
                need(local["call_index"] is None and not local["returned"] and not local["verified"]
                     and call["returned"] and call["work"]["route"] in ("STOP", "I", "IT"),
                     "non_T_path_has_no_native_call")
                continue
            index = local["call_index"]
            need(type(index) is int and index == len(record["joined_native_calls"])
                 and local["returned"] and local["verified"], "one_native_call_per_reached_at")
            actual, node = o["calls"][index], control["node"]
            need(actual["index"] == index and actual["binding_index"] == local["binding_index"]
                 and actual["mode"] == call["mode"] and actual["fourth_ticket"] == call["tickets"][3]
                 == node["ticket"] and actual["returned"] == actual["expected"] == node["selected"]
                 and actual["verified"] and actual["error"] is None,
                 "native_return_drives_actual_fixed_at_node")
            if call["returned"]:
                out = call["output"]
                need(actual["initial_token"] == out["initial_token"]
                     and actual["refined_token"] == out["refined_token"]
                     and out["at_native_call_index"] == index
                     and out["at_native_elf_sha256"] == ELF_PIN["sha256"]
                     and out["route"] == ("T" if actual["returned"] == 0 else "TI"),
                     "native_selected_path_and_returned_output")
            else:
                failed = call["failed_work"]
                need(call["expected_error"] == "single_path_forward_budget"
                     and failed["nodes"][2]["selected"] == actual["refined_token"]
                     and failed["rejected_operation"]["name"] == "image_refiner.2",
                     "native_call_preserved_before_original_budget_failure")
            record["joined_native_calls"].append(call["index"])
        need(len(record["joined_bindings"]) == MAX_BINDINGS
             and len(record["joined_native_calls"]) == MAX_CALLS
             and sum(i < 27 for i in record["joined_native_calls"]) == 18
             and sum(i >= 27 for i in record["joined_native_calls"]) == 600,
             "native_18_qualification_plus_600_positive_paths")
        record["audit_completed"] = True
    except BaseException as error:
        record["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise
    return record

