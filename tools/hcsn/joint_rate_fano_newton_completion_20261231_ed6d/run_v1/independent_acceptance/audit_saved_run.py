"""Read-only acceptance of one saved run; imports no solver, editor or trainer."""
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import struct
import sys

sys.set_int_max_str_digits(30000)
BASE = Path(__file__).resolve().parent.parent
SOURCE = BASE / "source"
RUN = Path("/tmp/hepta-newton-completion-ed6d-run001")
OWNED = Path("/tmp/hepta-newton-completion-ed6d-owned001")
OUTPUT = Path(__file__).resolve().parent
REQUEST = "hcsn-joint-rate-fano-newton-completion-20261231-ed6d-v1"
MANIFEST_SHA = "7921b047773af268dc5f3be3c9036cd2484dd9cd3e3db213da152fbe9410c9b2"
WRAPPER_SHA = "56455364f876d84a3e2c88f2da628ffc3a1bbe41093e3f9709fd7aec44755d5b"
NEW = "tools/hcsn/joint_rate_fano_newton_completion_20261231_ed6d/"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def fraction_summary(value):
    value = F(value)
    text = str(value)
    return dict(decimal_display=format(float(value), ".17g"),
                canonical_fraction_sha256=sha(text.encode()),
                canonical_fraction_characters=len(text))


def pair(values):
    low, high = map(F, values)
    if not 0 < low <= high:
        raise ValueError("Expected a positive ordered actual moment interval")
    return low, high


def check(name, value):
    checks[name] = bool(value)


checks = {}
manifest_raw = (BASE / "EXECUTION_MANIFEST.json").read_bytes()
manifest = json.loads(manifest_raw)
result_raw = (RUN / "RESULTS.json").read_bytes()
result = json.loads(result_raw)
edit = result["edit"]
wrapper = read(OWNED / "WRAPPER_STATUS.json")
handshake = read(OWNED / "RESOURCE_HANDSHAKE.json")
ready = read(OWNED / "WORKER_READY.json")
gate = read(OWNED / "SCIENCE_GO.json")
request = read(OWNED / "OWNED_REQUEST.json")
protocol = read(SOURCE / NEW / "PROTOCOL.json")
old = read(SOURCE / "inputs/FINITE_INVERSE_RESULTS.json")["domain"]
newton = read(SOURCE / "tools/hcsn/rate_variability_20261231_r11/finite_inverse/monotone_fixed_box_20261231/run_v1/RESULTS.json")
source_rows = {}
for row in manifest["files"]:
    path = SOURCE / row["path"]
    raw = path.read_bytes()
    source_rows[row["path"]] = dict(bytes=len(raw), sha256=sha(raw))
check("22_frozen_source_and_input_bytes", len(source_rows) == 22
      and sha(manifest_raw) == MANIFEST_SHA
      and source_rows == {x["path"]: {"bytes": x["bytes"], "sha256": x["sha256"]}
                          for x in manifest["files"]}
      and source_rows[NEW + "run_owned_newton.py"]["sha256"] == WRAPPER_SHA)
source_hashes = {p: row["sha256"] for p, row in source_rows.items()}
check("all_before_after_source_chains_identical", source_hashes == result["source_sha256_before"]
      == result["source_sha256_after"] and source_rows == request["source_before"]
      == wrapper["source_after"] and wrapper["source_unchanged"] is True)
check("outer_worker_result_binding", wrapper["science_accepted"] is True
      and wrapper["worker_returncode"] == wrapper["exit_code"] == 0
      and wrapper["state"] == "succeeded" and result["accepted"] is True
      and result["status"] == "completed"
      and result["request_id"] == wrapper["request_id"] == REQUEST
      and result["manifest_sha256"] == wrapper["manifest_sha256"] == MANIFEST_SHA
      and wrapper["science_result"] == dict(bytes=len(result_raw), sha256=sha(result_raw),
                                            execution_id=result["execution_id"]))
check("saved_editor_terminal_matches_outer_record", read(RUN / "EDIT_RESULTS.json") == edit)
summary = read(RUN / "SUMMARY.json")
check("summary_is_exact_outer_projection", all(result.get(k) == v for k, v in summary.items()))
check("18_registered_run_checks_true", len(result["checks"]) == 18
      and all(v is True for v in result["checks"].values()))
check("actual_worker_resource_receipts", handshake["worker"] == ready
      and ready["identity"] == wrapper["worker_identity"] == gate["worker_identity"]
      and ready["parent_pid"] == handshake["parent"]["identity"]["pid"]
      and ready["rlimit_as"] == [768 * 1024**2] * 2
      and ready["rlimit_cpu"] == [200, 210]
      and ready["rlimit_fsize"] == [32 * 1024**2] * 2
      and ready["rounding_mode"] == 0 and ready["parent_death_signal_number"] == 15
      and all(x == [0] for x in ready["thread_affinities"].values())
      and handshake["logical_cpu"] == 0
      and handshake["parent"]["rlimit_as"] == [256 * 1024**2] * 2
      and handshake["total_address_limit_bytes"] == 1024**3)
check("worker_reobserved_real_resources", result["resources"]["observed"] == handshake
      and result["resources"]["sha256"] == sha((OWNED / "RESOURCE_HANDSHAKE.json").read_bytes())
      and result["resources"]["actual_address_limits"] == ready["rlimit_as"]
      and result["resources"]["actual_cpu_limits"] == ready["rlimit_cpu"]
      and result["resources"]["actual_affinity"] == [0]
      and result["resources"]["actual_rounding_mode"] == 0
      and result["resources"]["actual_parent_death_signal"] == 15)
check("owned_terminal_and_time_gates", wrapper["owned_worker_reaped"] is True
      and wrapper["science_gate_written"] is True and wrapper["worker_creation_unknown"] is False
      and result["scientific_seconds_through_final_checks"] < 180
      and wrapper["worker_elapsed_at_exit"] <= 240
      and wrapper["elapsed_worker_wrapper_seconds"] < 360)

rate, h = F(21, 50), F(1, 5)
target_c = (F(old["ideal_cv2_interval"][1]) + F(old["normalized_target_domain"][1])) / 2
fano = target_c * (1 - rate * h)**2
targets = dict(rate=rate, normalized=target_c, fano=fano)
drift = tuple(map(F, old["drift_domain"]))
check("original_target_and_small_domain_exact", {k: F(v) for k, v in edit["targets"].items()} == targets
      and F(old["rate_domain"][0]) < rate < F(old["rate_domain"][1])
      and F(old["normalized_target_domain"][0]) < target_c < F(old["normalized_target_domain"][1])
      and target_c > F(old["ideal_cv2_interval"][1])
      and tuple(map(F, edit["domain"]["drift"])) == drift
      and edit["saved_proposal_provenance"]["expanded_domain_used"] is False
      and edit["target_candidates"] == 1)
check("saved_proposal_was_not_a_fresh_solve", newton["new_ODE_solves"] == 0
      and newton["analytic_root_proposals"] == 1
      and all(row["actual_moments_queried"] is False and row["clock_written"] is False
              for row in newton["saved_newton"]["encoded_candidates"]))
formats = []
for index, (name, code, c_hex, tolerance) in enumerate((
        ("F64", "d", "bc9025459ba2dbbf", F(1, 10**9)),
        ("F32", "f", "da14ddbe", F(1, 10**7)))):
    row = edit["formats"][index]
    call = edit["point_calls"][index]
    query = call["query"]
    raw = (RUN / "edit" / ("PROPOSED_" + name + ".bin")).read_bytes()
    qualified = (RUN / "edit" / ("QUALIFIED_" + name + ".bin")).read_bytes()
    c, s = map(F, struct.unpack("<2" + code, raw))
    m0, m1 = pair(query["ideal_intervals"]["r"])
    v0, v1 = pair(query["ideal_intervals"]["w"])
    clock = (1 / rate - h) / ((m0 + m1) / 2)
    d0, d1 = h + s * m0, h + s * m1
    boxes = dict(rate=(1 / d1, 1 / d0), fano=(s*s*v0 / d1**2, s*s*v1 / d0**2),
                 cv2=(v0 / m1**2, v1 / m0**2))
    errors = {key: max(abs(x - target) for x in boxes[key])
              for key, target in (("rate", rate), ("fano", fano), ("cv2", target_c))}
    check(name + "_same_saved_c_and_own_actual_point", raw[:struct.calcsize("<" + code)].hex() == c_hex
          and row["format"] == name and call["kind"] == "stored_format"
          and call["status"] == "completed" and row["point_call_index"] == index
          and F(query["c"]) == F(call["c"]) == c
          and query["run_index"] == index and F(query["x"]) == F(17, 20)
          and drift[0] < c < drift[1])
    check(name + "_clock_generated_from_actual_mean_and_encoded", F(row["proposed_s"]) == clock
          and raw == struct.pack("<2" + code, float(c), float(clock))
          and F(1) < s < F(3, 2) and F(row["stored_s"]) == s)
    check(name + "_independent_exact_interval_and_gate", all(tuple(map(F,
          row["observation"]["ideal_intervals"][key])) == box for key, box in boxes.items())
          and F(row["rate_error_upper"]) == errors["rate"] <= tolerance
          and F(row["fano_error_upper"]) == errors["fano"] <= tolerance
          and F(row["normalized_error_upper"]) == errors["cv2"]
          and F(row["rate_error_gate"]) == F(row["fano_error_gate"]) == tolerance
          and (name != "F64" or errors["cv2"] <= F(1, 10**10)))
    check(name + "_actual_write_readback_and_qualified_copy", raw == qualified
          and raw.hex() == row["storage"]["hex"] == row["qualified_storage"]["hex"]
          and sha(raw) == row["storage"]["sha256"] == row["qualified_storage"]["sha256"])
    formats.append(dict(format=name, c=str(c), clock=str(s), pair_hex=raw.hex(),
        sha256=sha(raw), rate_error=fraction_summary(errors["rate"]),
        fano_error=fraction_summary(errors["fano"]), normalized_error=fraction_summary(errors["cv2"]),
        joint_gate=str(tolerance), gate_decision_used_exact_fraction=True))

expected_counts = dict(solves=2, steps=314, field_transform_terms=36267,
    coefficient_rounds=128*314, recurrence_products=2904*314, residual_products=4950*314,
    queries=2, observations=2, point_attempts=2, bisection_points=0, stored_format_points=2,
    parameter_write_attempts=4, parameter_write_completions=4, control_attempts=10)
check("exact_final_operation_counts", edit["budget"]["counts"] == expected_counts
      == edit["budget"]["request_limits"] == protocol["success_counts"]
      and edit["field_preparation_attempts"] == edit["field_preparation_completed"] == 1
      and not edit["budget"]["rejections"])
names = ("complex_rate", "nan_rate", "bool_rate", "sequence_normalized", "rate_boundary",
         "normalized_boundary", "custom_real", "wrong_saved_domain",
         "F32_leaves_narrow_domain", "wide_overlapping_interval")
check("ten_original_controls_including_nonoracle_overlap", tuple(x["name"] for x in
      edit["controls"]["records"]) == names and all(x["passed"] is True for x in edit["controls"]["records"])
      and edit["controls"]["custom_real_conversions"] == edit["controls"]["new_scientific_oracle_calls"] == 0)
check("four_real_file_completions", len(edit["parameter_files"]) == 4
      and all(row["verified_complete"] is True and row["opened"] is True
          and row["flush_completed"] is True and row["fsync_completed"] is True
          and row["readback_completed"] is True and row["attempt_count"] == i+1
          and row["completion_count"] == i+1 and row["bytes_written"] == row["bytes"]
          for i, row in enumerate(edit["parameter_files"])))
events, by_kind = Counter(), {}
journal_ok = True
with gzip.open(RUN / "STEP_EVENTS.jsonl.gz", "rt") as stream:
    for sequence, line in enumerate(stream):
        event = json.loads(line)
        journal_ok &= event["sequence"] == sequence
        kind, row = event["kind"], event["record"]
        events[kind] += 1
        if kind in ("solve_started", "solve_completed", "query", "observation", "step_completed"):
            by_kind.setdefault(kind, []).append(row)
check("complete_gzip_event_sequence_and_identity", journal_ok and sum(events.values()) == 516
      == result["journal"]["events"] and result["journal"]["closed"] is True
      and (RUN / "STEP_EVENTS.jsonl.gz").stat().st_size == result["journal"]["bytes"]
      and sha((RUN / "STEP_EVENTS.jsonl.gz").read_bytes()) == result["journal"]["sha256"])
check("journal_contains_exactly_two_actual_point_paths", events["solve_started"] == events["solve_completed"]
      == events["query"] == events["observation"] == events["edit_point_started"]
      == events["edit_point_completed"] == 2 and events["step_completed"] == 314
      and events["prepared_cell"] == 157 and events["field_prepared"] == 1
      and events["parameter_write_started"] == events["parameter_write_completed"] == 4
      and not any("bisection" in kind for kind in events))
step_costs_ok = True
for index in range(2):
    run = edit["budget"]["runs"][index]
    started = by_kind["solve_started"][index]
    c = F(formats[index]["c"])
    step_costs_ok &= (run["completed_steps"] == 157 and run["status"] == "constructed"
                    and F(started["c"]) == c
                    and F(started["exact_initial_r"]) == -1/c
                    and F(started["exact_initial_z"]) == 1/c**2
                    and F(started["exact_initial_w"]) == -2*F(8,25)/c**3
                    and F(started["exact_initial_t"]) == 6*F(8,25)/c**4)
    steps = [row for row in by_kind["step_completed"] if row["run"] == index]
    step_costs_ok &= len(steps) == 157 and [row["step"] for row in steps] == list(range(157))
    previous = run["start_counts"]
    increments = dict(steps=1, coefficient_rounds=128, recurrence_products=2904, residual_products=4950)
    for row in steps:
        step_costs_ok &= all(row["counts"][key] - previous[key] == increments.get(key, 0)
                             for key in previous)
        previous = row["counts"]
    step_costs_ok &= previous == run["end_counts"]
    check("journal_query_and_observation_match_" + str(index),
          by_kind["query"][index]["result"] == edit["point_calls"][index]["query"]
          and by_kind["observation"][index]["result"] == edit["formats"][index]["observation"])
check("every_step_cost_and_four_initial_states_exact", step_costs_ok)
check("no_extra_scientific_method_or_production_adoption", all(edit[key] == 0 for key in (
      "new_analytic_proposals", "new_root_search_calls", "new_raw_HX_calls", "new_HX_field_builds",
      "new_stochastic_paths", "finite_difference_calls", "backprop_calls", "gradient_descent_calls"))
      and result["runtime_adopted"] is edit["runtime_adopted"] is wrapper["runtime_adopted"] is False
      and result["whole_request_file_admission"] == {
          "PROPOSED_F64.bin": False, "PROPOSED_F32.bin": False,
          "QUALIFIED_F64.bin": True, "QUALIFIED_F32.bin": True})
artifacts = []
for directory in (RUN, OWNED):
    for path in sorted(directory.rglob("*")):
        if path.is_file():
            raw = path.read_bytes()
            artifacts.append(dict(path=str(path), bytes=len(raw), sha256=sha(raw)))
total = sum(row["bytes"] for row in artifacts)
check("artifact_total_includes_final_status", total == wrapper["aggregate_artifact_bytes_including_status"]
      == 6182451 and total - (OWNED / "WRAPPER_STATUS.json").stat().st_size
      == wrapper["aggregate_artifact_bytes_before_status"] and total <= 32*1024**2)
check("worker_stdout_and_stderr_consistent", (OWNED / "WORKER_STDERR.txt").stat().st_size == 0
      and read(OWNED / "WORKER_STDOUT.txt")["execution_id"] == result["execution_id"]
      and read(OWNED / "WORKER_STDOUT.txt")["accepted"] is True)
check("all_read_artifacts_unchanged_after_audit", all(sha(Path(row["path"]).read_bytes()) == row["sha256"]
      for row in artifacts) and all(sha((SOURCE / path).read_bytes()) == row["sha256"]
                                   for path, row in source_rows.items()))
audit = dict(schema="hepta.hcsn.saved-newton-two-point.independent-acceptance.v1",
    request_id=REQUEST, execution_id=result["execution_id"], accepted=all(checks.values()),
    review_kind="Independent saved-byte/source/Fraction verification; no scientific replay",
    checks=checks, new_solves=0, new_queries=0, new_fits=0, imported_scientific_modules=0,
    runtime_adopted=False, source_commit=result["source_commit"],
    execution_manifest=dict(path=str(BASE / "EXECUTION_MANIFEST.json"), sha256=MANIFEST_SHA),
    source_files=source_rows, targets={k: fraction_summary(v) for k,v in targets.items()},
    formats=formats, actual_operation_counts=expected_counts, actual_journal_event_counts=dict(events),
    cost_scope="This new request only; historical R11 initial/derivative and original R12 failure costs are not zeroed or included in this total",
    original_arithmetic_controls_journal_note="Nine rejection controls have start/completed events; tenth overlap control is in the original returned controls record. All ten are counted.",
    science_seconds=result["scientific_seconds_through_final_checks"],
    worker_exit_wall_seconds=wrapper["worker_elapsed_at_exit"],
    wrapper_seconds=wrapper["elapsed_worker_wrapper_seconds"],
    worker_rusage=result["worker_rusage"], owned_child_rusage=wrapper["child_rusage"],
    resource_handshake_sha256=sha((OWNED / "RESOURCE_HANDSHAKE.json").read_bytes()),
    parameter_flags=result["whole_request_file_admission"],
    artifacts=artifacts, aggregate_artifact_bytes=total,
    numerical_display_note="Displayed decimals are rounded. Every gate was compared using exact Fraction arithmetic; long exact values remain in original RESULTS/query records, linked by hash.")
destination = OUTPUT / "INDEPENDENT_RESULTS.json"
with destination.open("x", encoding="utf-8") as stream:
    json.dump(audit, stream, ensure_ascii=False, indent=2, allow_nan=False)
    stream.write("\n")
print(json.dumps(dict(accepted=audit["accepted"], checks_passed=sum(checks.values()),
    checks_total=len(checks), new_solves=0, new_queries=0, new_fits=0,
    output=str(destination), bytes=destination.stat().st_size,
    sha256=sha(destination.read_bytes())), ensure_ascii=False))
raise SystemExit(0 if audit["accepted"] else 1)
