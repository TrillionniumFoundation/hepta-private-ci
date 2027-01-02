"""Bind one saved 34-window ABC result, then call one frozen empirical optimizer."""
from fractions import Fraction as F
import hashlib
import json

from output_mixture_optimizer import Arithmetic
from video_validation_ndu import maximize_video_validation

OPERATION = "ndu-video-validation-ndu34-282018-r399-v1"
ABC = {"bytes": 286956, "sha256": "9ffc2534b347472c5ea64eb648d3577a837249ad1dbb1a27d1e115417ff07925"}
RECEIPTS = {"bytes": 339304, "sha256": "960758aea06dd4d69806a664693739c1a779c6b9844f30def4073be71b43779c"}
SOURCE = {"bytes": 15957, "sha256": "4564f294b7193869b62fe1b971bd0387d9de4d210d2302138675abcdd940f474"}
RUNNER = {"bytes": 3364, "sha256": "13db86799851816dc9e8b2eaa04507158092ee12595721908965e494525f6331"}
ARCHIVE = {"bytes": 5616691, "sha256": "34e80d88ca1f7d5783397d83cf03fd0acd74df9674c8edc4db027a5a8c4586d9"}
PREFIX = "exact_validation_run_v2/"
MEMBERS = ("VALIDATION_EXACT_QUADRATIC.v3.py", "RUN_EXACT_VALIDATION_ONCE.v2.py",
           PREFIX + "START.json", PREFIX + "ACTUAL.json", PREFIX + "stdout.bin",
           PREFIX + "stderr.bin", PREFIX + "OUTER_EXEC.original.json", PREFIX + "result/RESULT.json")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def decode(raw):
    def pairs(items):
        out = {}
        for name, value in items:
            if name in out:
                raise ValueError("duplicate JSON key")
            out[name] = value
        return out

    def invalid_constant(value):
        raise ValueError("nonfinite JSON token")

    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                      parse_float=str, parse_constant=invalid_constant)


def bounded_error(error):
    raw = str(error).encode("utf-8", "backslashreplace")
    prefix = raw[:8192].decode("utf-8", "ignore").encode()
    return {"type": type(error).__name__, "message": prefix.decode(),
            "message_utf8_bytes": len(raw), "message_sha256": hashlib.sha256(raw).hexdigest(),
            "retained_prefix_bytes": len(prefix), "retained_complete": len(prefix) == len(raw)}


def checked_json(raw, expected, label, report, cap=1 << 20):
    row = {"label": label, "status": "STARTED", "expected": expected}
    report["input_reads"].append(row)
    report["current_input"] = row
    require(type(raw) is bytes and len(raw) <= cap, "bounded bytes input: " + label)
    row["observed"] = digest(raw)
    require(expected is None or row["observed"] == expected, "whole bytes changed: " + label)
    row["phase"] = "JSON"
    obj = decode(raw)
    row.update(status="COMPLETE", phase="complete")
    report["current_input"] = None
    return obj


def decimal_fraction(item, field, row):
    row["current_field"] = field
    require(type(item) is dict and {"numerator", "denominator"} <= set(item),
            "producer rational object")
    raw = {"numerator": item["numerator"], "denominator": item["denominator"]}
    row["raw_fractions"][field] = raw
    for name in ("numerator", "denominator"):
        text = raw[name]
        row["current_integer"] = name
        require(type(text) is str and 1 <= len(text) <= 156, "bounded decimal integer")
        digits = text[1:] if text.startswith("-") else text
        require(digits.isascii() and digits.isdecimal(), "decimal integer syntax")
        value = int(text)
        require(str(value) == text and abs(value).bit_length() <= 512,
                "canonical decimal integer bit bound")
        if name == "numerator":
            numerator = value
        else:
            denominator = value
    require(denominator > 0, "positive exact denominator")
    value = F(numerator, denominator)
    require((value.numerator, value.denominator) == (numerator, denominator),
            "producer fractions must already be reduced")
    row["fractions"][field] = value
    row["current_integer"] = None
    row["current_field"] = None
    return value


def bind_receipts(raw, abc_raw, report):
    packet = checked_json(raw, RECEIPTS, "producer_receipts", report)
    require(type(packet) is dict and type(packet.get("files")) is list,
            "complete producer packet")
    members = packet["files"]
    require(len(members) == 8, "producer packet member count")
    saved = {}
    for ordinal, member in enumerate(members):
        row = {"ordinal": ordinal, "status": "STARTED", "name": None}
        report["receipt_members"].append(row)
        report["current_receipt"] = row
        require(type(member) is dict, "producer member record")
        row["name"] = member.get("filename")
        name = row["name"]
        require(name in MEMBERS and name not in saved, "producer member identity")
        text = member["content"]
        require(type(text) is str, "producer text member")
        data = text.encode("utf-8")
        require(len(data) <= 1 << 20, "producer member cap")
        row["expected"] = {"bytes": member["bytes"], "sha256": member["sha256"]}
        row["observed"] = digest(data)
        require(row["observed"] == row["expected"], "producer member pin")
        saved[name] = data
        row["status"] = "COMPLETE"
    report["current_receipt"] = None
    require(set(saved) == set(MEMBERS), "complete producer member set")
    require(saved[PREFIX + "result/RESULT.json"] == abc_raw, "same actual ABC original")
    require(digest(saved[MEMBERS[0]]) == SOURCE and digest(saved[MEMBERS[1]]) == RUNNER,
            "actual producer source pins")
    start, actual = decode(saved[PREFIX + "START.json"]), decode(saved[PREFIX + "ACTUAL.json"])
    outer = decode(saved[PREFIX + "OUTER_EXEC.original.json"])
    stdout = decode(saved[PREFIX + "stdout.bin"])
    report["producer_observation"] = {
        "start": start, "actual": actual, "outer_exit_code": outer.get("exit_code"),
        "outer_chunk_id": outer.get("chunk_id"), "lineage": packet.get("lineage"),
        "archive_currently_reread": False, "producer_interpreter_whole_pin_available": False}
    require(outer.get("exit_code") == 0 and outer.get("chunk_id") == "0e6a02",
            "original local outer terminal")
    outer_body = decode(outer["output"].encode())
    require(outer_body["actual"] == actual and
            outer_body["actual_pin"] == digest(saved[PREFIX + "ACTUAL.json"]),
            "outer actual full-byte join")
    require(actual["status"] == "COMPLETE" and actual["passed"] is True and
            actual["child_exit_code"] == 0 and actual["timeout"] is False and
            actual["first_error"] is None and actual["secondary_errors"] == [],
            "producer terminal success")
    require(actual["source_unchanged"] is True and actual["archive_unchanged"] is True and
            start["source_before"] == actual["source_after"] == SOURCE and
            start["archive_before"] == actual["archive_after"] == ARCHIVE,
            "producer source and archive before/after")
    require(actual["result"] == ABC and stdout["result"] == ABC and
            actual["stdout"] == digest(saved[PREFIX + "stdout.bin"]) and
            actual["stderr"] == digest(saved[PREFIX + "stderr.bin"]) and
            saved[PREFIX + "stderr.bin"] == b"", "producer complete streams and result")
    require(stdout["status"] == "COMPLETE" and stdout["rows"] == 34 and
            stdout["first_error"] is None and stdout["model_calls"] == 0 and
            actual["model_calls"] == 0 and start["model_calls"] == 0,
            "producer saved-data-only counts")
    require(packet["lineage"]["exact_curve_result"] == "6c1fb9b638bdde7d729b56e08b927cbfa98b6919" and
            packet["lineage"]["one_line_successor"] == "aa8c1b809e5584ed8411bfb7407455ec041827d3" and
            packet["lineage"]["original_failure"] == "fa91f4cbfe23a263fdb29c44f55a5a63def0305a",
            "original failure and actual successor lineage")
    report["producer_receipt_join_complete"] = True


def capture_diagnostics(coefficients, kernel, report):
    work_journal = {}
    report["capture_diagnostic_work"] = work_journal
    work = Arithmetic(work_journal)
    groups = []
    report["capture_diagnostics"] = groups
    for capture, begin in (("boat", 0), ("hockey", 17)):
        sums = {"copy": F(0), "step100": F(0), "selected_candidate": F(0)}
        group = {"capture": capture, "indices": list(range(begin, begin + 17)),
                 "status": "STARTED", "sums": sums, "rows": [], "means": {},
                 "same_global_candidate_weight": kernel["result"]["candidate_weight"],
                 "accepted_weight": kernel["result"]["accepted_weight"],
                 "selection_or_feasibility_constraint": False, "current": None}
        groups.append(group)
        for index in range(begin, begin + 17):
            row = {"index": index, "status": "STARTED",
                   "copy": coefficients[index][2],
                   "step100": kernel["atoms"][index]["step100_mse"],
                   "selected_candidate": kernel["selected_atoms"][index]["mse"]}
            group["rows"].append(row)
            for name in sums:
                group["current"] = {"index": index, "field": name, "phase": "sum"}
                sums[name] = work.op("+", sums[name], row[name])
            row["status"] = "COMPLETE"
        for name, value in sums.items():
            group["current"] = {"field": name, "phase": "mean"}
            group["means"][name] = work.op("/", value, F(17))
        group["current"] = {"phase": "difference_from_COPY"}
        group["selected_MSE_minus_COPY"] = work.op(
            "-", group["means"]["selected_candidate"], group["means"]["copy"])
        group["MSE_no_worse_than_COPY"] = group["selected_MSE_minus_COPY"] <= 0
        group.update(status="COMPLETE", current=None)
    work_journal.update(status="COMPLETE", phase="complete")
    require(work_journal["operations"] == 110, "fixed capture diagnostic operation count")


def run_saved_video(abc_raw, receipts_raw, contract_raw, report):
    require(type(report) is dict and not report, "fresh saved task report")
    report.update(schema="hepta.video.validation-ndu-saved-task.v1", status="STARTED",
                  objective_family="global_terminal_empirical_quality",
                  H36_recursive_improvement_claimed=False,
                  input_reads=[], receipt_members=[], input_rows=[], kernel={},
                  current_input=None, current_receipt=None, current_row=None,
                  first_error=None, kernel_entered=0, kernel_returned=0,
                  producer_receipt_join_complete=False, actual_curve_bytes_bound=False,
                  model_calls=0, neural_forward_calls=0, provider_calls=0, h_calls=0,
                  hia_calls=0, producer_replays=0, old_optimizer_calls=0,
                  test_read=False, fees_included=False, deployment_admitted=False)
    try:
        contract = checked_json(contract_raw, None, "input_contract", report, 65536)
        require(contract["schema"] == "hepta.video.validation-ndu-input.v1" and
                contract["operation_key"] == OPERATION and
                contract["objective_family"] == "global_terminal_empirical_quality",
                "fixed input contract")
        require(contract["actual_result"]["pin"] == ABC and
                contract["producer_receipts"]["pin"] == RECEIPTS and
                contract["producer_algorithm"] == SOURCE and contract["producer_runner"] == RUNNER and
                contract["archive"] == ARCHIVE, "fixed original identities")
        require(contract["analysis"] == {
            "atom_count": 34, "beta": {"numerator": "1", "denominator": "4"},
            "d": {"numerator": "1", "denominator": "1"}, "iterations": 40, "precision": 64,
            "selection_split": "validation", "captures": ["boat", "hockey"],
            "windows_per_capture": 17, "pixels_per_window": 12288,
            "coefficient_convention": "A*w^2+B*w+c", "fees_included": False,
            "test_used": False, "per_capture_constraints": False},
            "fixed empirical objective and finite search")
        bind_receipts(receipts_raw, abc_raw, report)
        actual = checked_json(abc_raw, ABC, "actual_curve_result", report)
        require(actual["schema"] == "hepta.video.validation-exact-quadratic.v1" and
                actual["status"] == "COMPLETE" and actual["first_error"] is None and
                actual["secondary_errors"] == [], "complete actual ABC result")
        require({k: actual["archive"][k] for k in ("bytes", "sha256")} == ARCHIVE,
                "same archived saved word inputs")
        require(all(type(actual[k]) is int and actual[k] == 0 for k in
                    ("model_calls", "neural_forward", "tensor_object_loads",
                     "test_payloads_decoded", "torch_imports")) and
                actual["new_policy_weight_frozen"] is False and
                actual["test_used_for_weight_selection"] is False,
                "producer scope must remain saved validation only")
        require(type(actual["exact_word_scale_exponent"]) is int and
                actual["exact_word_scale_exponent"] == -149 and
                actual["saved_pixel_triples_processed"] == 34 * 12288,
                "binary32 coefficient provenance counts")
        rows = actual["rows"]
        require(type(rows) is list and len(rows) == 34, "actual row count")
        coefficients = []
        for index, supplied in enumerate(rows):
            row = {"index": index, "status": "STARTED", "raw_fractions": {},
                   "fractions": {}, "current_field": None, "current_integer": None}
            report["input_rows"].append(row)
            report["current_row"] = row
            capture = "boat" if index < 17 else "hockey"
            require(type(supplied) is dict and type(supplied["index"]) is int and
                    supplied["index"] == index and supplied["capture"] == capture and
                    type(supplied["window_start"]) is int and
                    supplied["window_start"] == index % 17 and
                    supplied["pixel_count"] == 12288, "fixed original row order")
            row.update(capture=capture, window_start=index % 17, pixel_count=12288)
            horizons = supplied["horizons"]
            require(type(horizons) is list and len(horizons) == 4 and
                    all(h["horizon"] == j + 1 and h["pixel_count"] == 3072
                        for j, h in enumerate(horizons)), "four saved horizon diagnostics")
            values = tuple(decimal_fraction(supplied[name], name, row) for name in ("A", "B", "c"))
            coefficients.append(values)
            row["status"] = "COMPLETE"
        report["current_row"] = None
        report.update(actual_curve_bytes_bound=True,
                      original_source_inputs=actual["inputs"],
                      original_storage_pins=actual["storage_pins"],
                      original_direction_counts=actual["direction_counts"])
        report["kernel_entered"] += 1
        answer = maximize_video_validation(tuple(coefficients), report["kernel"],
                                           iterations=40, precision=64)
        report["kernel_returned"] += 1
        report["result"] = answer
        kernel = report["kernel"]
        require(answer is kernel["result"] and kernel["status"] == "COMPLETE" and
                kernel["first_error"] is None and kernel["calls_entered"] == kernel["calls_returned"] == 1,
                "single complete new kernel return")
        require(kernel["square_root_calls"] == kernel["square_root_returns"] == 3 and
                len(kernel["atoms"]) == len(kernel["selected_atoms"]) == 34 and
                kernel["input_accumulator"]["admitted_atoms"] ==
                kernel["input_accumulator"]["accumulated_atoms"] == 34 and
                0 <= kernel["operations"] <= 2893 and len(kernel["search"]) <= 40 and
                2 <= len(kernel["derivatives"]) <= 42, "fixed work envelope")
        require(kernel["legacy_optimizer_calls"] == kernel["neural_forward_calls"] ==
                kernel["model_calls"] == 0, "forbidden prior or model execution")
        capture_diagnostics(tuple(coefficients), kernel, report)
        decision = answer["decision"]
        require(decision in ("COPY_PROVEN_OPTIMAL", "POSITIVE_VALIDATION_NDU_IMPROVEMENT",
                            "POSITIVE_DIRECTION_INTERVAL_INCONCLUSIVE"), "three scientific outcomes")
        report["status"] = ("INCONCLUSIVE" if decision == "POSITIVE_DIRECTION_INTERVAL_INCONCLUSIVE"
                            else "PASS")
        report["scope"] = "FROZEN_34_WINDOW_VALIDATION_EMPIRICAL_QUALITY_ONLY"
        return report
    except BaseException as error:
        if report["first_error"] is None:
            report["first_error"] = bounded_error(error)
        report["status"] = "FAILED"
        raise
