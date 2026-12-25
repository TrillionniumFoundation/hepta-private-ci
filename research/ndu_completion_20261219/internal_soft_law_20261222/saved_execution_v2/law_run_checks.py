"""Two fixed groups; admission of the actual closed qualification, never a replay."""
import json
import time
import law_cases
import law_format_cases

NAMES = tuple(law_cases.NAMES) + tuple(law_format_cases.NAMES)


def need(ok, why):
    if not ok:
        raise ValueError(why)


def new_record():
    return dict(passed=False, expected_names=list(NAMES), names=[], reports={},
                group_status={"law": "not_run", "format": "not_run"}, first_error=None,
                cases_completed=0, model_calls=0, reverse_calls=0, updates=0,
                random_draws=0, exp_calls=0, log_calls=0)


def run(record, deadline):
    try:
        need(record == new_record(), "fresh_eighteen_case_record")
        for name, function, expected in (
            ("law", law_cases.run_cases, law_cases.NAMES),
            ("format", law_format_cases.run_format_cases, law_format_cases.NAMES)):
            need(time.monotonic() < deadline, "qualification_deadline_before_group")
            record["group_status"][name] = "started_individual_completion_unresolved"
            result = function()
            record["reports"][name] = result
            need(result["passed"] is True and tuple(result["names"]) == tuple(expected),
                 "fixed_complete_case_names:" + name)
            need(time.monotonic() < deadline, "qualification_deadline_after_group")
            record["group_status"][name] = "complete"
            record["names"].extend(result["names"])
            record["cases_completed"] += len(expected)
        need(tuple(record["names"]) == NAMES and record["cases_completed"] == 18,
             "exact_eighteen_complete_cases")
        record["passed"] = True
    except BaseException as error:
        record["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise


def admission(raw, manifest_raw, binding, source, freeze_pin, manifest_pin):
    h = binding["actual_H"]
    need(type(h) is dict and set(h) == {"job_id", "request_digest", "exit_code", "complete",
        "durable", "terminal_confirmed", "stdout_eof", "stderr_eof"}
        and type(h["job_id"]) is str and bool(h["job_id"])
        and type(h["request_digest"]) is str and len(h["request_digest"]) == 64
        and all(c in "0123456789abcdef" for c in h["request_digest"])
        and type(h["exit_code"]) is int and h["exit_code"] == 0
        and all(h[k] is True for k in ("complete", "durable", "terminal_confirmed", "stdout_eof", "stderr_eof")),
        "actual_closed_new_qualification_H")
    need(json.loads(manifest_raw) == {"RESULT.json": binding["result"]},
         "complete_qualification_original_inventory")
    r = json.loads(raw)
    need(r["schema"] == "hepta.internal-soft-law.owner-result.v1" and r["stage"] == "qualification"
        and r["source_revision"] == 1 and r["passed"] is True and r["first_error"] is None
        and r["final_errors"] == [] and r["input_before"] == r["input_after"] == {}
        and r["source_before"] == r["source_after"] == source
        and r["source_freeze"] == freeze_pin and r["source_manifest"] == manifest_pin
        and r["study"] is None and r["outputs"] == {}, "actual_same_source_qualification")
    cases = r["qualification_cases"]
    need(cases["passed"] is True and cases["first_error"] is None
        and cases["cases_completed"] == 18 and tuple(cases["names"]) == NAMES
        and cases["group_status"] == {"law": "complete", "format": "complete"}
        and all(cases[k] == 0 and type(cases[k]) is int for k in
                ("model_calls", "reverse_calls", "updates", "random_draws", "exp_calls", "log_calls")),
        "all_eighteen_returned_with_zero_model_work")
    epoch = r["current_epoch"]
    need(r["runtime_preflight_status"] == "complete_in_this_H"
        and epoch["snapshots"]["before"]["complete"] is True
        and epoch["snapshots"]["after"]["complete"] is True
        and all(r[n]["cleanup_errors"] == [] for n in
                ("named_IO_before_RESULT", "readback_IO_before_RESULT", "output_IO_before_RESULT")),
        "qualification_runtime_and_cleanup_closed")
    return dict(actual_H=h, result=binding["result"], manifest=binding["manifest"],
                source_freeze=freeze_pin, source_manifest=manifest_pin, cases=18,
                scope="new fixed synthetic law/format qualification; no old16, LP, or model replay")
