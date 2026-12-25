"""Read back finite qualification evidence; never recomputes a model or LP."""
import gzip
import io
import json
from pathlib import Path
from e96_qual_owner_io import need,strict


def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)


def check(book,root,result,plan,observation):
    observation.update(complete=False,fixtures_verified=0,case_rows_verified=0,
        case_raw_returned_bytes=0,EOF_probe_attempted=False,EOF_probe_returned_bytes=0)
    need(result["schema"] == "hepta.e96.finite-qualification-result.v1"
         and result["passed"] is True and result["failure"] is None
         and result["cases_not_run"] == [] and result["synthetic_fixture_scope"] is True,
         "complete_saved_qualification")
    for key in ("model_calls","reverse_API_calls","new_LP_solves","real_original_inputs_read",
                "real_NPZ_decodes","real_gzip_decodes"):
        need(type(result[key]) is int and result[key] == 0,"zero_original_science:"+key)
    need(result["model_derivative_correctness_proved"] is False
         and result["real_E96_science_passed"] is False,"qualification_claim_scope")
    report = result["qualifications"]
    cases = report["cases"]
    need(type(cases) is list and len(cases) == len(plan["cases"]) == 60,
         "all_sixty_saved_cases")
    for row,wanted in zip(cases,plan["cases"]):
        need(row["name"] == wanted["name"] and row["passed"] is True
             and encoded(row["expected_error"]) == encoded(wanted["expected_error"])
             and "postcondition_failure" not in row,"same_fixed_case_outcome")
        error = wanted["expected_error"]
        if error is None:
            need(row["outcome"] == "returned","expected_case_return")
        else:
            need(row["outcome"] == "raised" and row["error_type"] == error["type"]
                 and error["message"] in row["error"],"expected_case_rejection")
    counts = dict.fromkeys(plan["qualification_arithmetic_caps"],0)
    for item in report["arithmetic_instances"]:
        for name in counts:
            observed,offset = item["report"]["counts"][name],item["counter_offsets"][name]
            need(type(observed) is type(offset) is int and 0 <= offset <= observed,
                 "registered_qualification_integer_counts")
            if offset:
                need(item["case"] == "A16_synthetic_counter_boundary"
                     and name == "dyadic_inputs" and offset == 2000000,"only_planned_counter_offset")
            counts[name] += observed-offset
    need(counts == report["registered_core_calls"]
         and all(0 <= counts[k] <= cap for k,cap in plan["qualification_arithmetic_caps"].items()),
         "saved_qualification_work_caps")
    last = {}
    for event in report["fixture_events"]:
        path = Path(event["path"])
        need(path.parent == root/"fixtures" and path.name in {f"I{i:02}.bin" for i in range(1,18)}
             and event["complete"] is True and event["written"] == event["bytes"],
             "complete_owned_fixture_event")
        if str(path) in last:
            need(path.name == "I02.bin" and event["mutation"] is True,"only_planned_fixture_mutation")
        else:
            need(event["mutation"] is False,"initial_fixture_create")
        last[str(path)] = {k:event[k] for k in ("bytes","sha256")}
    need(len(last) == 17 and report["fixture_files"] == 17 and report["fixture_mutations"] == 1
         and len(report["fixture_events"]) == 18 and report["synthetic_npz_admissions"] == 6
         and report["fixture_reserved_bytes"] == report["fixture_written_bytes"] <= 2 << 20,
         "complete_fixture_and_decoder_counts")
    for path,pin in sorted(last.items()):
        book.read(Path(path),pin)
        observation["fixtures_verified"] += 1
    raw,pin = book.read(root/"QUALIFICATION_CASES.jsonl.gz",limit=4 << 20,body=True)
    returned,probe = 0,0
    with gzip.GzipFile(fileobj=io.BytesIO(raw),mode="rb") as stream:
        for row in cases:
            book.checkpoint()
            remaining = (4 << 20)-returned
            need(remaining > 0,"saved_case_raw_budget")
            line = stream.readline(min((4 << 20)+1,remaining))
            returned += len(line)
            observation["case_raw_returned_bytes"] = returned
            need(line.endswith(b"\n") and len(line) > 0
                 and encoded(strict(line)) == encoded(row),"same_each_saved_case")
            observation["case_rows_verified"] += 1
        observation["EOF_probe_attempted"] = True
        extra = stream.read(1)
        probe = len(extra)
        observation["EOF_probe_returned_bytes"] = probe
        need(not extra,"saved_case_stream_exact_EOF")
    io_report = result["io_before_final_result"]
    need(io_report["errors"] == [] and io_report["records_written"]
         == {"QUALIFICATION_CASES.jsonl.gz":60}
         and io_report["streams_closed"] == ["QUALIFICATION_CASES.jsonl.gz"]
         and io_report["caps"]["total_bytes"] == 4 << 20
         and io_report["compressed_written_bytes"] <= 4 << 20
         and io_report["raw_reserved_bytes"] == {"QUALIFICATION_CASES.jsonl.gz":returned},
         "closed_capped_qualification_writer")
    book.checkpoint()
    observation["complete"] = True
    return dict(passed=True,cases=60,expected_returns=15,expected_rejections=45,
        fixture_files=17,fixture_mutations=1,fixture_identities=last,
        synthetic_npz_admissions=6,core_registered_calls=counts,
        saved_case_stream=pin,case_raw_returned_bytes=returned,EOF_probe_returned_bytes=probe,
        case_raw_cap=4 << 20,EOF_probe_cap=1,model_reexecutions=0,LP_reexecutions=0,
        scope="Independent saved outcomes, counts and bytes; no repeat of qualification calculations.")
