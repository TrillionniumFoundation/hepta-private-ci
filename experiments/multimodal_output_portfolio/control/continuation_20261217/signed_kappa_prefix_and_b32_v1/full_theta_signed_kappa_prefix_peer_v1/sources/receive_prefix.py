"""Independent reception of the actual nine-file signed-kappa failure prefix.

This is a data/provenance receiver. It never imports scientific sources or the
future full-endpoint receiver, and never replays a norm, gradient, contraction,
solver, model, codec or inverse. Normal reception preserves original exit1 and
INCOMPLETE_FIXED_MENU; it cannot certify a new candidate or infeasibility.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback

JOB = "1a2961a5430-d253-1580"
INPUT_SHA = "8e995562ce6242c7eddbe71d9f11acd8190c1292cff5a73887d2ef01fef904ea"
DRIVER_SHA = "62e4b621ede2aa92aeba94bcd12dcccdddde6e55d9d89f1f1875fc30698c0057"
KERNEL_SHA = "bc65c67f68368a440798675d5e8281269acdb09bf27e6e71429379d497960a03"
MANIFEST_SHA = "b66db36a719333775c57245d1996411da69e7aa2691bce0e50e7edae39a19b45"
PREFIX_NAMES = ("ADMISSION.json", "ORIGINAL_TRAIN_FLOORS.json", "BANK_TRAIN.json",
                "ANCHOR_ADMISSION.json", "BASELINE_PHASEI_STATUS.json",
                "PROGRESS_FINAL.json", "RUNTIME.json", "RESULT.json", "ARTIFACT_MANIFEST.json")
IDS = ("P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
FIXTURES = ("zero_and_signed_zero", "unit", "positive_negative", "rho_equality",
            "half_rho_equality", "smallest_hg", "largest_f32", "mixed_exponents")
START_CPU, START_WALL = time.process_time(), time.monotonic()
CHECKS, READ_BYTES = 0, 0
READS, PUBLISHED = {}, []
FILE_CAP, READ_CAP, CHECK_CAP = 2 << 20, 32 << 20, 200000


def need(ok, message):
    global CHECKS
    CHECKS += 1
    if CHECKS % 1024 == 0:
        work_check()
    if not ok:
        raise ValueError(message)


def work_check():
    if (time.process_time() - START_CPU > 6 or time.monotonic() - START_WALL > 12
            or READ_BYTES > READ_CAP or CHECKS > CHECK_CAP):
        raise RuntimeError("fixed prefix data work budget exceeded")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def read(pin, cap=FILE_CAP):
    global READ_BYTES
    need(type(pin) is dict and type(pin["bytes"]) is int and 0 <= pin["bytes"] <= cap <= FILE_CAP,
         "bounded complete file identity")
    path = Path(pin["path"])
    need(path.is_absolute() and path.resolve() == path, "canonical read-only input path")
    first = path.lstat()
    need(stat.S_ISREG(first.st_mode) and not path.is_symlink() and first.st_size == pin["bytes"],
         "ordinary complete input file")
    with path.open("rb") as handle:
        opened = os.fstat(handle.fileno())
        raw = handle.read(cap + 1)
        closed = os.fstat(handle.fileno())
    last = path.lstat()
    stamp = lambda item: (item.st_dev, item.st_ino, item.st_size, item.st_mtime_ns, item.st_ctime_ns)
    need(stamp(first) == stamp(opened) == stamp(closed) == stamp(last)
         and len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "stable complete original bytes")
    READ_BYTES += len(raw)
    identity = {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}
    need(READS.setdefault(str(path), identity) == identity, "one immutable complete path identity")
    work_check()
    return raw


def text_status(raw):
    outer = parse(raw)
    need(outer["isError"] is False and outer["structuredContent"] is None
         and len(outer["content"]) == 1 and outer["content"][0]["type"] == "text",
         "complete original MCP terminal wrapper")
    value = parse(outer["content"][0]["text"].encode("utf-8"))
    need(value["job_id"] == JOB and value["state"] == "failed" and value["exit_code"] == 1
         and value["output_complete"] is True and value["output_durable"] is True
         and value["terminal_publication_confirmed"] is True and value["terminal_publication_protocol"] == 1
         and value["automatic_retry"] is False and value["cancelled"] is False and value["timed_out"] is False
         and value["log_truncated"] == {"stdout": False, "stderr": False}
         and value["log_synced"] == {"stdout": True, "stderr": True}
         and value["log_errors"] == {"stdout": None, "stderr": None}
         and value["log_bytes"] == {"stdout": {"seen": 102, "stored": 102},
                                   "stderr": {"seen": 309, "stored": 309}},
         "actual normal publication of failed original process, without retry or fabricated success")
    return value


def norm_shape(record, expected_label, coordinates, max_nonzero):
    need(record["label"] == expected_label and record["coordinate_words"] == coordinates
         and type(record["nonzero_words"]) is int and 0 <= record["nonzero_words"] <= max_nonzero
         and record["E_min"] == -171 and record["E_max"] == 127
         and record["mantissa_limb_bits"] == [18, 18, 17]
         and record["coefficient_shifts"] == [0, 18, 36, 54, 72]
         and record["grid_denominator_power"] == 446 and record["integer_scatter_calls"] == 5
         and record["float_norm_used_for_scale"] is False, "bounded original norm-record schema")
    bins = record["integer_bins"]
    need(type(bins) is list and len(bins) == 5, "all five stored coefficient lanes")
    for row in bins:
        need(type(row) is list and len(row) == 299, "all299 stored exponent bins")
        for value in row:
            need(type(value) is int and 0 <= value < (1 << 57), "bounded saved integer bin")
    need(type(record["grid_numerator"]) is str and 1 <= len(record["grid_numerator"]) <= 218
         and record["grid_numerator"].isdigit(), "bounded saved numerator text")
    need(type(record["exact_square_sum"]) is list and len(record["exact_square_sum"]) == 2
         and all(type(x) is str and 1 <= len(x) <= 4096 for x in record["exact_square_sum"]),
         "bounded saved rational text; not recomputed by this receiver")


def receive(spec):
    need(spec["schema"] == "signed-kappa-original-failure-prefix-input.v1"
         and spec["execution_authority"] == "ROOT-only-data-reception"
         and spec["scientific_execution_authorized"] is False, "fixed data-only prefix contract")
    original = parse(read(spec["scientific_input"], 65536))
    need(spec["scientific_input"]["sha256"] == INPUT_SHA
         and original["schema"] == "neural-media-full-theta-phase1-signed-kappa-restoration.v1",
         "unchanged original scientific input")
    need(len(spec["scientific_sources"]) == len(original["sources"]) == 12
         and set(spec["scientific_sources"]) == set(original["sources"]), "whole12-source byte closure")
    for name, pin in spec["scientific_sources"].items():
        prior = original["sources"][name]
        need(pin["bytes"] == prior["bytes"] and pin["sha256"] == prior["sha256"], "complete source identity")
        read(pin, 131072)  # Text bytes only; no import, AST, compile or project execution.
    need(original["sources"]["run_signed_kappa_restoration.py"]["sha256"] == DRIVER_SHA
         and original["sources"]["signed_kappa_restoration.py"]["sha256"] == KERNEL_SHA,
         "the actual unique signed-kappa producer")
    binding = parse(read(spec["native_binding"], 65536))
    need(spec["native_binding"]["bytes"] == original["native_reuse_binding"]["bytes"]
         and spec["native_binding"]["sha256"] == original["native_reuse_binding"]["sha256"],
         "same previous native byte-reception binding")
    terminal = text_status(read(spec["terminal"], 65536))
    transport = parse(read(spec["transport"], 65536))
    need(transport["schema"] == "root.signed-kappa-original-prefix-transport.v1"
         and transport["normal_transport"] is True and transport["job_id"] == JOB
         and transport["original_exit_code"] == 1 and transport["scientific_complete"] is False
         and transport["actual_trees_entered"] == 0 and transport["automatic_replay"] is False
         and transport["total_bytes"] == 405901
         and transport["complete_stdout_bytes"] == 102 and transport["complete_stderr_bytes"] == 309,
         "ROOT transport preserves failed process identity and exact original prefix")
    root = Path(spec["actual_root"])
    need(root.is_absolute() and root.resolve() == root, "canonical copied prefix root")
    need(set(spec["actual_files"]) == set(PREFIX_NAMES), "all nine complete original files")
    inventory = list(root.iterdir())
    need(len(inventory) == 9 and {p.name for p in inventory} == set(PREFIX_NAMES)
         and all(p.is_file() and not p.is_symlink() for p in inventory),
         "no candidate/proposal/tree artifact exists in the complete dedicated actual prefix")
    objects, file_pins = {}, []
    for name in PREFIX_NAMES:
        pin = spec["actual_files"][name]
        need(Path(pin["path"]) == root / name, "one canonical original prefix artifact")
        raw = read(pin)
        git = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()
        item = {"name": name, "bytes": len(raw), "sha256": sha(raw)}
        need(next(row for row in transport["files"] if row["name"] == name) == {**item, "git_blob": git},
             "every file agrees with ROOT complete-byte transport and Git identity")
        file_pins.append(item)
        objects[name] = parse(raw)
    manifest = objects["ARTIFACT_MANIFEST.json"]
    need(spec["actual_files"]["ARTIFACT_MANIFEST.json"]["sha256"] == MANIFEST_SHA
         and manifest["schema"] == "complete-normal-or-failure-prefix.v1"
         and manifest["scientific_status"] == "INCOMPLETE_FIXED_MENU"
         and manifest["fixed_menu_completed"] is False and manifest["publication_complete"] is True
         and manifest["all_files_created_exclusively"] is True
         and manifest["files"] == file_pins[:-1] and manifest["payload_bytes"] == 404724
         and sum(row["bytes"] for row in file_pins) == 405901,
         "complete original failure manifest without missing-case promotion")
    admission, result, runtime = (objects[name] for name in ("ADMISSION.json", "RESULT.json", "RUNTIME.json"))
    need(admission["schema"] == original["schema"] and admission["input_sha256"] == INPUT_SHA
         and admission["input_bytes"] == 19101 and admission["menu"] == original["menu"]
         and admission["budget"] == original["budget"]
         and admission["cloud_priority_status"] == original["cloud_priority_status"]
         and admission["no_previous_unknown_job_replayed"] is True,
         "same fixed menu and original wall/CPU limits")
    for name, pin in original["sources"].items():
        need(admission["input_pins"][pin["path"]] == {"bytes": pin["bytes"], "sha256": pin["sha256"]},
             "admission binds every complete source")
    need(result["schema"] == original["schema"] and result["input_sha256"] == INPUT_SHA
         and result["status"] == "INCOMPLETE_FIXED_MENU" and result["fixed_menu_completed"] is False
         and result["proposal_completed"] is False and result["publication_complete"] is True
         and result["resource_failure"] is True and result["exception_type"] == "Limited"
         and result["exception"] == "fixed scientific work time"
         and result["deployment_accepted"] is False and result["no_retry_or_omitted_case_success"] is True,
         "original incomplete resource result is retained exactly")
    expected_stack = ("line 1000, in run", "line 734, in propose_direction",
                      "line 281, in build_coefficients", "line 141, in exact_square_sum",
                      "line 79, in check", "Limited: fixed scientific work time")
    need(all(part in result["traceback"] for part in expected_stack), "saved original stopping stack")
    progress = objects["PROGRESS_FINAL.json"]
    expected_counters = {"actual_trees_entered": 0, "actual_trees_returned": 0,
        "bank_codec_decodes": 64, "bank_codec_decodes_entered": 64, "bank_codec_decodes_returned": 64,
        "bank_splits_loaded": 1, "cohort_assessments": 0, "cold_context_exact_matches": 0,
        "inverse_calls": 0, "inverse_comparisons": 0, "legacy_enclosures": 0, "local_evaluations": 0}
    need({key: value for key, value in result["counters"].items() if key != "checks"} == expected_counters
         and {key: value for key, value in progress["counters"].items() if key != "checks"} == expected_counters
         and result["counters"]["checks"] == 83928 and progress["counters"]["checks"] == 83920,
         "zero actual candidates and complete saved counter snapshots, including later publication checks")
    need(progress["progress"] == {"stage": "admission"}, "outer progress is a coarse stage, not norm profiling")
    proposal = progress["proposal_progress"]
    need(set(proposal) == {"fixed_norm_functional_contract", "l2_basis_records", "native_reuse", "row", "stage"}
         and proposal["stage"] == "l2_basis_metadata" and proposal["row"] == 25
         and len(proposal["l2_basis_records"]) == 25, "actual prefix ends before completion of native norm row25")
    functional = proposal["fixed_norm_functional_contract"]
    need(functional["fixed_functional_cases"] == 8 and functional["input_words"] == 13
         and functional["not_neural_or_quality_cases"] is True and len(functional["records"]) == 8,
         "complete saved original eight-fixture prefix; no fixture reexecution")
    for row, name, size in zip(functional["records"], FIXTURES, (2, 1, 2, 1, 1, 1, 1, 4)):
        need(row["name"] == name and row["passed"] is True
             and type(row["input_f64_hex"]) is str and len(row["input_f64_hex"]) == 16 * size,
             "fixed fixture identity and saved completion flag")
        norm_shape(row["norm_record"], "fixture:" + name, size, size)
    reuse = proposal["native_reuse"]
    need(reuse["schema"] == "received-native-quality-gradient-reuse.v1" and reuse["binding"] == binding
         and reuse["new_VJP_calls"] == 0 and reuse["VJP_correctness_reproved"] is False
         and reuse["serialized_objective_exact_gradient"] is False
         and reuse["new_complete_contractions_required"] == 2304 and len(reuse["records"]) == 48,
         "all48 original declarations retained; no new native gradient or completed matrix")
    for j, record in enumerate(reuse["records"]):
        need(record["ordinal"] == j and record["context"] == j // 6
             and record["modality"] == 1 + (j % 6) // 2
             and record["family"] == ("continuous_q" if j % 2 == 0 else "legacy_cell")
             and record["video_id"] == IDS[j // 6] and record["dtype"] == "f32le"
             and record["parameter_words"] == 827123 and record["native_before_any_F64_conversion"] is True
             and record["file"]["name"] == "gradients/%02d.f32le" % j
             and record["file"]["bytes"] == 3308492 and len(record["blocks"]) == 16,
             "complete fixed native declaration order, without rereading tensor files")
    expected_validation = {"block_sha256_checks": 416, "complete_gradient_validation_bytes": 86020792,
        "complete_gradient_validation_calls": 26, "new_VJP_calls": 0, "new_graphs": 0,
        "new_model_or_codec_calls": 0, "row_validation_calls": [1] * 26 + [0] * 22,
        "unused_zero_byte_checks": 78}
    need(reuse["validation"] == expected_validation, "reported26 complete row validations, not claimed48")
    for j, row in enumerate(proposal["l2_basis_records"]):
        need(row["row"] == j and row["source_gradient_sha256"] == reuse["records"][j]["file"]["sha256"]
             and row["text_projection_before_exact_norm_and_scale"] is True
             and row["nominal_L2_radius"] == ["127", "1024"]
             and row["F32_word_image_inclusion_claimed"] is False,
             "all25 completed masked-basis record identities")
        norm_shape(row["exact_norm"], "native:" + str(j), 827123, 535203)
    need({key: value for key, value in runtime.items() if key != "actual"} == admission["runtime"],
         "unchanged original interpreter/cgroup/thread observations")
    observed = runtime["actual"]
    need(all(type(observed[key]) in (int, float) and math.isfinite(observed[key]) and observed[key] >= 0
             for key in ("cpu_seconds", "wall_seconds", "peak_rss_bytes"))
         and observed["cpu_seconds"] < original["budget"]["work_cpu_seconds"]
         and original["budget"]["work_wall_seconds"] <= observed["wall_seconds"] <
             original["budget"]["publication_wall_deadline"]
         and observed["peak_rss_bytes"] < original["budget"]["memory_max_bytes"],
         "recorded wall work limit exceeded while reported CPU and RSS remained below their caps")
    cgroup = runtime["cgroup"]
    need(cgroup["affinity"] == [0] and cgroup["nice"] == 15
         and cgroup["values"]["memory.max"] == "1073741824"
         and cgroup["values"]["memory.swap.max"] == "0"
         and cgroup["values"]["cpu.max"] == "100000 100000"
         and runtime["threads"] == runtime["interop_threads"] == 1
         and runtime["torch_version"] == "2.14.1+cpu" and runtime["deterministic_algorithms"] is True,
         "retained original carrier observation; this receiver does not rerun it")
    bank = objects["BANK_TRAIN.json"]
    need(bank["ids"] == list(IDS) and len(bank["identities"]) == 72 and bank["eval_loaded"] is False
         and bank["actual_encoder_forwards"] == 0 and bank["summary"]["selected_split"] == "train"
         and bank["summary"]["train_count"] == 8 and bank["summary"]["eval_count"] == 0,
         "saved train-only bank declaration")
    floors = objects["ORIGINAL_TRAIN_FLOORS.json"]
    need(floors["context_ids"] == list(IDS) and len(floors["floors"]) == 8
         and all(len(row) == 4 for row in floors["floors"]) and floors["threshold_changes"] is False
         and floors["mapping_sha256"] == "f01eab5190e4ce0cb02c93e6f3cdd02776dae1f02f566969fc92e2e2d05067e5",
         "original32 threshold table is retained, not modified")
    anchors = objects["ANCHOR_ADMISSION.json"]
    need(len(anchors["contexts"]) == 8 and anchors["exact_text_byte_checks"] == 152
         and anchors["baseline_kappa_feasible_under_all_laws"] is False
         and anchors["prior_receipt_not_reexecuted_here"] is True,
         "no common-feasible baseline is substituted for the original anchor")
    baseline = objects["BASELINE_PHASEI_STATUS.json"]
    quality = baseline["quality"]
    need(baseline["source_assessment"] == original["baseline_assessment"]
         and baseline["no_new_baseline_model_or_NDU_run"] is True and baseline["no_strict_Slater_assumed"] is True
         and quality["all_laws_available"] is True and quality["all96_original_kappa_pass"] is False
         and quality["all96_target_pass"] is False and quality["all96_baseline_nonregression_pass"] is True
         and quality["nonregression_is_explicit_additional_PhaseI_requirement"] is False
         and quality["nonregression_is_reported_diagnostic_only"] is True
         and quality["target_is_original_kappa_not_max_with_baseline"] is True and len(quality["rows"]) == 96,
         "baseline declarations and new original-kappa gate remain distinct")
    for j, row in enumerate(quality["rows"]):
        law = ("continuous_q", "fine64_q", "legacy_hamilton16")[j // 32]
        context, mode = (j % 32) // 4, j % 4
        need((row["law"], row["context"], row["modality"]) == (law, context, mode)
             and row["available"] is True and row["quality"] == row["q0"]
             and row["kappa"] == row["target"] == floors["floors"][context][mode]
             and row["baseline_nonregression_margin"] == ["0", "1"]
             and row["baseline_nonregression_pass"] is True,
             "all96 baseline rows retain the original unshifted threshold and anchor identities")
    original_reads = list(READS.values())
    for pin in original_reads:
        read(pin)
    work_check()
    return {"schema": "signed-kappa-original-failure-prefix-reception.v1", "normal_data_reception": True,
        "original_job_id": JOB, "original_exit_code": 1, "original_scientific_status": "INCOMPLETE_FIXED_MENU",
        "original_fixed_menu_completed": False, "original_publication_complete": True,
        "original_prefix_files": file_pins, "original_prefix_total_bytes": 405901,
        "whole_prefix_full_read_passes": 2, "all_data_dependency_postimages": len(original_reads),
        "original_terminal": spec["terminal"], "original_transport": spec["transport"],
        "original_scientific_input": spec["scientific_input"], "scientific_sources": spec["scientific_sources"],
        "observed_progress": {"fixed_functional_records": 8, "fixed_functional_input_words": 13,
            "completed_basis_records": 25, "completed_basis_ordinals": list(range(25)),
            "current_basis_row": 25, "current_basis_norm_completion_record_present": False,
            "reported_native_validation": expected_validation,
            "stored_norm_records_shape_checked": 33, "stored_integer_bins_shape_checked": 49335,
            "new_unique_matrix_completion_record_present": False, "completed_solver_record_present": False,
            "completed_direction_present": False, "candidate_checkpoint_files": 0,
            "actual_tree_calls_reported": 0, "new_actual_quality_coordinates": 0,
            "new_actual_NDU_values": 0},
        "original_runtime": runtime, "original_counters": result["counters"],
        "wall_limit_interpretation": {
            "failure_stack_at_norm_entry_work_check": True,
            "per_stage_cpu_or_wall_timing_present": False,
            "scatter_kernel_identified_as_runtime_cause": False,
            "CPU_wait_IO_or_scheduling_cause_identified": False},
        "scope": {"scientific_source_imports": 0, "AST_or_compile_calls": 0, "Torch_imports": 0,
            "native_tensor_files_read": 0, "new_norm_or_scale_recomputations": 0,
            "new_contractions": 0, "solver_replays": 0, "new_model_calls": 0, "new_codec_calls": 0,
            "new_inverse_calls": 0, "new_candidate_selection": False,
            "original_reported_partial_norm_arithmetic_independently_proved": False,
            "baseline_media_or_quality_independently_recomputed_here": False,
            "actual_full_endpoint_receiver_executed": False,
            "a_common_feasible_thetaF_certified": False, "infeasibility_proved": False,
            "original_failure_promoted_to_success": False, "automatic_replay_or_retry": False}}


def signal_limit(number, _frame):
    raise RuntimeError("fixed prefix reception resource signal " + str(number))


def publish(output, name, data):
    if (time.process_time() - START_CPU >= 8 or time.monotonic() - START_WALL >= 16
            or name not in ("RESULT.json", "FAILURE.json", "MANIFEST.json")):
        raise RuntimeError("fixed prefix publication budget")
    raw = canonical(data)
    if len(raw) > 2 << 20 or sum(row["bytes"] for row in PUBLISHED) + len(raw) > 4 << 20:
        raise RuntimeError("fixed prefix publication byte cap")
    path = output / name
    with path.open("xb") as handle:
        if handle.write(raw) != len(raw):
            raise OSError("incomplete prefix receipt write")
        handle.flush()
        os.fsync(handle.fileno())
    if path.read_bytes() != raw:
        raise OSError("prefix receipt complete readback differs")
    pin = {"name": name, "bytes": len(raw), "sha256": sha(raw)}
    PUBLISHED.append(pin)
    return pin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    signal.signal(signal.SIGALRM, signal_limit)
    signal.signal(signal.SIGXCPU, signal_limit)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 16 - (time.monotonic() - START_WALL)))
    need(sys.implementation.name == "cpython" and sys.version_info >= (3, 11), "bounded standard-library carrier")
    input_path = Path(args.input)
    need(input_path.is_absolute() and input_path.resolve() == input_path
         and input_path.stat().st_size <= 65536, "complete canonical input contract")
    raw = read({"path": str(input_path), "bytes": input_path.stat().st_size, "sha256": args.input_sha256}, 65536)
    spec = parse(raw)
    need(Path(spec["receiver_source"]["path"]) == Path(__file__).resolve(), "executing pinned prefix receiver")
    read(spec["receiver_source"], 131072)
    budget = spec["budget"]
    need(budget == {"work_cpu_seconds": 6, "work_wall_seconds": 12,
        "publication_cpu_soft_seconds": 8, "publication_cpu_hard_seconds": 9,
        "publication_wall_seconds": 16, "RLIMIT_AS_bytes": 536870912,
        "input_file_cap_bytes": 2097152, "total_read_cap_bytes": 33554432,
        "aggregate_check_cap": 200000, "output_file_cap_bytes": 2097152,
        "total_output_cap_bytes": 4194304, "source_file_cap_bytes": 131072}, "complete frozen data budget")
    output = Path(spec["output_root"])
    need(output.is_absolute() and output.resolve() == output, "fresh canonical receipt output")
    output.mkdir(parents=True, exist_ok=False)
    try:
        result = receive(spec)
        result.update(input_sha256=args.input_sha256, receiver_source=spec["receiver_source"],
            independent_metadata_checks=CHECKS, bytes_read=READ_BYTES,
            cpu_seconds=time.process_time() - START_CPU, wall_seconds=time.monotonic() - START_WALL,
            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)
        result_pin = publish(output, "RESULT.json", result)
        manifest_pin = publish(output, "MANIFEST.json", {
            "schema": "signed-kappa-failure-prefix-reception-publication.v1", "normal_data_reception": True,
            "original_science_still_incomplete": True, "files": list(PUBLISHED), "publication_complete": True})
        print(canonical({"normal_data_reception": True, "original_scientific_status": "INCOMPLETE_FIXED_MENU",
                         "original_exit_code": 1, "result": result_pin, "manifest": manifest_pin}).decode("ascii"), end="")
        return 0
    except BaseException as error:
        failure = {"schema": "signed-kappa-prefix-reception-failure.v1", "normal_data_reception": False,
            "original_exit_code": 1, "original_scientific_status": "INCOMPLETE_FIXED_MENU",
            "input_sha256": args.input_sha256, "error_type": type(error).__name__, "error": str(error),
            "traceback": traceback.format_exc(limit=10), "checks": CHECKS, "bytes_read": READ_BYTES,
            "originals_modified": False, "scientific_reexecution": False}
        try:
            pin = publish(output, "FAILURE.json", failure)
            manifest_pin = publish(output, "MANIFEST.json", {
                "schema": "signed-kappa-failure-prefix-reception-publication.v1", "normal_data_reception": False,
                "files": list(PUBLISHED), "publication_complete": True})
            print(canonical({"normal_data_reception": False, "failure": pin, "manifest": manifest_pin}).decode("ascii"), end="")
        except BaseException as publication_error:
            print(canonical({"normal_data_reception": False, "publication_complete": False,
                             "error": str(publication_error), "known_files": PUBLISHED}).decode("ascii"), end="")
        return 1
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


if __name__ == "__main__":
    raise SystemExit(main())
