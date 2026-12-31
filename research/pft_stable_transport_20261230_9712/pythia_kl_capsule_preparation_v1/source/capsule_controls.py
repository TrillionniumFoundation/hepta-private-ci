"""New finite controls for the capsule adapter, without original arrays or models."""
import argparse
import copy
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import subprocess
import sys
import time
import traceback
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prep_common as common
import prepare_capsule as capsule
import npz_reader


def npy_fixture(shape, descr, payload):
    header = repr({"descr": descr, "fortran_order": False, "shape": shape}).encode("ascii")
    header += b" " * ((-10-len(header)-1) % 16) + b"\n"
    return b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header + payload


def archive_fixture(values):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
        for name, raw in values.items():
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            archive.writestr(info, raw)
    return stream.getvalue()


def panel_fixture():
    payloads = {"call_ids": ((1,), "<i8", struct.pack("<q", 7)),
                "hidden": ((1, 128), "<f4", bytes(128*4)),
                "logits": ((1, 50304), "<f4", bytes(50304*4))}
    arrays = {name: {"shape": list(shape), "dtype": "int64" if descr == "<i8" else "float32",
                      **common.identity(raw)} for name, (shape, descr, raw) in payloads.items()}
    packed = archive_fixture({name+".npy": npy_fixture(*value) for name, value in payloads.items()})
    record = {"call_id": 7, "stage": "parent_target", "label": "fixture", "input_ids": [1, 2],
              "input_length": 2, "completed": True, "validated": True, "model_invocation_attempted": True,
              "hidden_sha256": arrays["hidden"]["sha256"], "logits_sha256": arrays["logits"]["sha256"]}
    scientific = {"native_stage_artifacts": {"parent_target": {
        "path": "PARENT_TARGET.npz", **common.identity(packed), "arrays": arrays}}, "forward_records": [record]}
    return scientific, {capsule.BASE+"PARENT_TARGET.npz": packed}, [{"id": "fixture", "input_ids": [1, 2]}]


def outer_fixture():
    names = [capsule.BASE+n for n in capsule.NPZ_NAMES] + [capsule.BASE+n for n in
             ("RESULTS.json", "CANDIDATE_MANIFEST.json", "LOAD_SCHEMA.private.json", "OUTPUT_MANIFEST.json")]
    names += [capsule.BASE+n for n in ("PARENT_FREE.npz", "CANDIDATE_PROTECT.npz", "CANDIDATE_FREE.npz")]
    names += ["fixture_unused_"+str(i)+".txt" for i in range(10)]
    values = {name: ("fixture:"+name).encode("ascii") for name in names}
    inventory = [{"name": name, **common.identity(raw)} for name, raw in values.items()]
    contents = {"artifact_errors": [], "files": inventory, "missing_science_is_not_zero_work": True}
    values["ARCHIVE_CONTENTS.json"] = json.dumps(contents, sort_keys=True).encode()
    request = {"artifact_inventory": inventory, "archive_contents": {
        "name": "ARCHIVE_CONTENTS.json", **common.identity(values["ARCHIVE_CONTENTS.json"])}}
    return archive_fixture(values), request, {"artifact_inventory": copy.deepcopy(inventory)}


def execute_controls(args, result):
    trace = result["trace"]
    freeze, before = common.read_source_freeze(args.freeze, args.freeze_sha256, trace)
    result["source_before"] = before
    result["actual_resources"] = common.resource_record()
    request_pin = {"path": args.request, "bytes": Path(args.request).stat().st_size, "sha256": args.request_sha256}
    request = common.read_json_pin(request_pin, trace)
    common.require(request == {"schema": "pft.kl.capsule-controls-request.v1",
        "source_freeze_sha256": args.freeze_sha256, "groups": 8,
        "original_npz_or_models": False, "automatic_retry": False}, "CONTROLS_REQUEST")
    root = Path(__file__).resolve().parent
    common.require(Path(sys.argv[0]).resolve() == root/"capsule_controls.py", "CONTROL_ENTRY_PATH")
    for module in (common, capsule, npz_reader):
        common.require(Path(module.__file__).resolve() == root/(module.__name__+".py"), "CONTROL_IMPORT_PATH")
    allowed = {"argv": None, "spawn_attempted": 0}
    guards = result["guard"]
    def guard(event, values):
        if event == "import" and values and str(values[0]).split(".")[0] in (
                "numpy", "torch", "transformers", "tokenizers", "safetensors"):
            guards["forbidden_import_attempts"] += 1
            raise RuntimeError("CONTROL_NUMERIC_IMPORT")
        if event == "subprocess.Popen":
            allowed["spawn_attempted"] += 1
            common.require(allowed["spawn_attempted"] == 1 and list(values[1]) == allowed["argv"], "CONTROL_SUBPROCESS_SCOPE")
        elif event.startswith("socket.") or event in ("os.system", "os.exec", "os.posix_spawn", "os.fork"):
            guards["network_or_extra_process_attempts"] += 1
            raise RuntimeError("CONTROL_OFFLINE")
        if event == "open" and values and isinstance(values[0], (str, bytes, os.PathLike)):
            if os.fsdecode(values[0]).lower().endswith((".safetensors", ".pt", ".pth", ".ckpt")):
                guards["checkpoint_open_attempts"] += 1
                raise RuntimeError("CONTROL_CHECKPOINT")
    sys.addaudithook(guard)
    def check(value, label):
        result["assertions"].append({"label": label, "passed": bool(value)})
        common.require(bool(value), "ASSERTION_"+label)
    def tracked_work():
        work = capsule.new_work()
        result["work_records"].append({"index": len(result["work_records"])+1, "counts": work})
        return work
    def rejects(function, code, label):
        error = None
        try:
            function()
        except Exception as caught:
            error = caught
        check(type(error) is ValueError and str(error) == code, label)
    def group(name, function):
        entry = {"name": name, "status": "running"}
        result["groups"].append(entry)
        try:
            function()
            entry["status"] = "passed"
        except Exception as error:
            entry.update(status="failed", exception={"type": type(error).__name__, "message": str(error),
                                                      "traceback": traceback.format_exc()})

    def exact_tiny_probability():
        work = tracked_work()
        got = capsule.summarize_native_row(bytes(16), (0, 1, 2), work, True)
        masses = got["binary64_probability_summary"]
        check(got["argmax"] == 0 and got["outside_argmax"] == 3, "zero_lowest_argmax")
        check(masses["edited_unnormalized_hex"] == [float(1).hex()]*3 and
              masses["outside_unnormalized_hex"] == float(1).hex(), "four_equal_hand_masses")
        check(work["exp_attempted"] == work["exp_returned"] == work["exp_validated"] == 4 and
              work["fsum_attempted"] == work["fsum_validated"] == 1, "tiny_probability_counts")
    group("hand_computable_equal_masses", exact_tiny_probability)

    def signed_zero():
        raw = struct.pack("<IIIII", 0x80000000, 0, 0xbf800000, 0, 0x80000000)
        work = tracked_work()
        got = capsule.summarize_native_row(raw, (1, 2, 4), work, False)
        check(got["argmax"] == 0 and got["outside_argmax"] == 0, "signed_zero_tie_lowest_index")
        check(capsule.outside_payload(raw, (1, 2, 4)) == raw[:4]+raw[12:16], "outside_exact_signed_zero_bytes")
        check(work["exp_attempted"] == work["fsum_attempted"] == 0, "no_exp_in_baseline_summary")
    group("signed_zero_and_byte_selection", signed_zero)

    def exceptional_numbers():
        for word in (0x7f800000, 0xff800000, 0x7fc00001):
            work = tracked_work()
            rejects(lambda: capsule.summarize_native_row(struct.pack("<IIII", word, 0, 0, 0),
                    (0, 1, 2), work, True), "NONFINITE_NATIVE_ROW", "nonfinite_"+hex(word))
            check(work["exp_attempted"] == 0, "nonfinite_rejected_before_exp_"+hex(word))
        work = tracked_work()
        rejects(lambda: capsule.summarize_native_row(struct.pack("<ffff", 0.0, -1e30, 0.0, 0.0),
                (0, 1, 2), work, True), "EXP_NONFINITE_OR_UNDERFLOW", "underflow_is_failure")
        check(work["exp_attempted"] == work["exp_returned"] == 2 and work["exp_validated"] == 1
              and work["exp_zero_observed"] == 1, "underflow_partial_cost")
    group("finite_and_underflow_rejection", exceptional_numbers)

    def bounded_work():
        work = tracked_work()
        work["exp_attempted"] = common.PREPARATION_PROTOCOL["maximum_exp_calls"]
        rejects(lambda: capsule.summarize_native_row(bytes(16), (0, 1, 2), work, True),
                "EXP_CALL_CAP", "injected_exp_counter_cap")
        check(work["exp_returned"] == 0 and work["exp_attempted"] == 603650, "cap_before_libm_call")
        work = tracked_work()
        work["fsum_attempted"] = common.PREPARATION_PROTOCOL["maximum_fsum_calls"]
        rejects(lambda: capsule.summarize_native_row(bytes(16), (0, 1, 2), work, True),
                "FSUM_CALL_CAP", "injected_fsum_counter_cap")
        check(work["exp_validated"] == 4 and work["fsum_returned"] == 0, "late_cap_retains_completed_exp")
        result["fault_injection"] = "Only the two caller-owned counters above are prefilled; production constants are unchanged."
    group("partial_work_caps_with_labelled_fault_injection", bounded_work)

    def stage_binding():
        scientific, members, labels = panel_fixture()
        work = tracked_work()
        panel, records = capsule.stage_panel("PARENT_TARGET.npz", 1, labels, scientific, members, npz_reader, work)
        check(panel["call_ids"].int64() == [7] and len(records) == 1, "synthetic_panel_call_identity")
        check(work["npz_archives_completed"] == 1 and work["npy_members_completed"] == 3, "synthetic_panel_counts")
        variants = [
            ("call_id", lambda s: s["forward_records"][0].update(call_id=8), "STAGE_CALL_IDS", 1),
            ("prefix", lambda s: s["forward_records"][0].update(input_ids=[3]), "STAGE_PREFIX_LABEL_BINDING", 1),
            ("completion", lambda s: s["forward_records"][0].update(completed=False), "STAGE_COMPLETION_BINDING", 1),
            ("capture_sha", lambda s: s["forward_records"][0].update(hidden_sha256="0"*64), "INDIVIDUAL_CAPTURE_SHA", 1),
            ("dtype", lambda s: s["native_stage_artifacts"]["parent_target"]["arrays"]["hidden"].update(dtype="float64"), "STAGE_ARRAY_LAYOUT", 0),
            ("archive_sha", lambda s: s["native_stage_artifacts"]["parent_target"].update(sha256="0"*64), "STAGE_NPZ_IDENTITY", 0),
        ]
        for name, mutate, code, decodes in variants:
            current = copy.deepcopy(scientific)
            mutate(current)
            work = tracked_work()
            rejects(lambda: capsule.stage_panel("PARENT_TARGET.npz", 1, labels, current, members, npz_reader, work), code, "reject_"+name)
            check(work["npz_archives_completed"] == decodes, "decode_count_"+name)
    group("new_stage_source_label_binding", stage_binding)

    def outer_binding():
        raw, request0, operator = outer_fixture()
        work = tracked_work()
        selected = capsule.load_selected_members(raw, request0, operator, work)
        check(len(selected) == 9 and work["selected_members_completed"] == 9, "exact_nine_selected_members")
        check(work["npz_archives_attempted"] == 0 and work["npy_members_attempted"] == 0, "outer_selection_is_not_npz_decode")
        changed = copy.deepcopy(request0)
        changed["artifact_inventory"][0]["sha256"] = "0"*64
        corresponding = {"artifact_inventory": copy.deepcopy(changed["artifact_inventory"])}
        rejects(lambda: capsule.load_selected_members(raw, changed, corresponding, tracked_work()),
                "SELECTED_MEMBER_IDENTITY", "selected_member_hash_refused")
        changed = copy.deepcopy(request0)
        changed["artifact_inventory"][0]["name"] = "changed_member.npz"
        corresponding = {"artifact_inventory": copy.deepcopy(changed["artifact_inventory"])}
        rejects(lambda: capsule.load_selected_members(raw, changed, corresponding, tracked_work()),
                "OUTER_FULL_MEMBER_ROSTER", "archive_name_mapping_refused")
        rejects(lambda: capsule.load_selected_members(raw, request0, {"artifact_inventory": []}, tracked_work()),
                "OLD_OPERATOR_INVENTORY", "operator_roster_refused")
    group("full_roster_selected_member_identity", outer_binding)

    def json_and_pins():
        rejects(lambda: common.strict_json(b'{"x":1,"x":2}'), "JSON_DUPLICATE_KEY", "duplicate_json")
        rejects(lambda: common.strict_json(b'{"x":NaN}'), "JSON_NONFINITE_CONSTANT", "nonfinite_json")
        rejects(lambda: common.pin_shape({"path": "/unused", "bytes": True, "sha256": "0"*64}), "PIN_BYTES", "bool_size")
        rejects(lambda: common.pin_shape({"path": "relative", "bytes": 0, "sha256": "0"*64}), "ABSOLUTE_PIN_PATH", "relative_pin")
        before = common.init_trace()
        rejects(lambda: common.bind_input("fixture", {"path": "/unused", "bytes": 1, "sha256": "0"*64},
                {"bytes": 2, "sha256": "1"*64}, {"trace": before, "input_pins_verified": {}}),
                "FIXED_INPUT_PIN_fixture", "fixed_identity_before_open")
        check(before["file_reads_attempted"] == 0, "wrong_pin_zero_read")
    group("strict_metadata_and_fixed_pin_gate", json_and_pins)

    def real_cli_refusal():
        out = Path(args.out)
        bad = {"schema": "intentionally_invalid_for_new_cli_control", "mode": "capsule",
               "source_freeze_sha256": args.freeze_sha256, "inputs": {}}
        request_record = common.write_json(out/"INVALID_REQUEST.json", bad, trace)
        argv = [sys.executable, "-I", "-B", str(root/"prepare_capsule.py"),
                "--request", str(out/"INVALID_REQUEST.json"), "--request-sha256", request_record["sha256"],
                "--freeze", args.freeze, "--freeze-sha256", args.freeze_sha256, "--out", str(out/"invalid_cli")]
        allowed["argv"] = argv
        nested = {"attempted": 1, "started": 0, "terminal": False, "exit_code": None,
                  "timeout": False, "kill_attempted": 0, "cpu_seconds": None, "wall_seconds": None,
                  "cost_scope": "nested in qualification child; do not add again to outer owned-child usage"}
        result["real_cli_control"] = nested
        started = time.monotonic()
        before_child = resource.getrusage(resource.RUSAGE_CHILDREN)
        process = None
        try:
            with (out/"invalid_cli.stdout.log").open("xb") as stdout, (out/"invalid_cli.stderr.log").open("xb") as stderr:
                process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                           cwd=root, close_fds=True, start_new_session=False)
                nested["started"] = 1
                try:
                    nested["exit_code"] = process.wait(timeout=10)
                    nested["terminal"] = True
                except subprocess.TimeoutExpired:
                    nested["timeout"] = True
        finally:
            if process is not None and not nested["terminal"]:
                nested["kill_attempted"] += 1
                try:
                    os.kill(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                try:
                    nested["exit_code"] = process.wait(timeout=2)
                    nested["terminal"] = True
                except subprocess.TimeoutExpired:
                    nested["cleanup_terminal_unknown"] = True
            if nested["terminal"]:
                after_child = resource.getrusage(resource.RUSAGE_CHILDREN)
                nested["cpu_seconds"] = (after_child.ru_utime+after_child.ru_stime
                                          -before_child.ru_utime-before_child.ru_stime)
                nested["wall_seconds"] = time.monotonic()-started
        check(nested["terminal"] and nested["exit_code"] == 1 and not nested["timeout"] and
              nested["kill_attempted"] == 0, "real_cli_expected_failure_terminal")
        path = out/"invalid_cli"/"PREPARATION_RESULT.private.json"
        trace["file_reads_attempted"] += 1
        with path.open("rb") as stream:
            raw = stream.read(1024**2+1)
        trace["file_bytes_returned"] += len(raw)
        common.require(len(raw) <= 1024**2, "CLI_RESULT_CAP")
        trace["file_reads_completed"] += 1
        trace["file_hashes_completed"] += 1
        observed = common.strict_json(raw)
        nested["result_identity"] = common.identity(raw)
        check(observed["status"] == "failed" and observed["exception"]["type"] == "ValueError" and
              observed["exception"]["message"] == "REQUEST_MODE", "real_cli_reaches_perform_schema")
        check(observed["input_pins_verified"] == {} and "capsule_work" not in observed and
              observed["model_loads"] == observed["forwards"] == 0, "real_cli_no_original_data_or_arrays")
        check(observed["source_before"] == observed["source_after"] == before and
              observed["cleanup_errors"] == [] and observed["all_successfully_read_input_pins_after_matched"] is True,
              "real_cli_full_source_and_request_after_binding")
        check(observed["guard"] == {"forbidden_import_attempts": 0, "network_or_process_attempts": 0,
                                     "checkpoint_open_attempts": 0}, "real_cli_guard_zero")
    group("actual_subprocess_cli_rejection_before_original_input", real_cli_refusal)
    result["explicit_subprocess_attempted"] = allowed["spawn_attempted"]
    common.require(len(result["groups"]) == 8 and all(g["status"] == "passed" for g in result["groups"]), "CONTROL_GROUP_FAILURE")
    common.require(len(result["assertions"]) == 48 and all(a["passed"] for a in result["assertions"]), "CONTROL_ASSERTION_FAILURE")


def main():
    parser = argparse.ArgumentParser()
    for name in ("request", "request-sha256", "freeze", "freeze-sha256", "out"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    result = {"schema": "pft.kl.capsule-controls.v1", "status": "running", "completed": False,
              "groups": [], "assertions": [], "trace": common.init_trace(), "cleanup_errors": [],
              "timing_errors": [], "work_records": [], "original_npz_decodes": 0,
              "model_loads": 0, "forwards": 0, "projection_calls": 0, "old_suites_rerun": 0,
              "guard": {"forbidden_import_attempts": 0, "network_or_extra_process_attempts": 0,
                        "checkpoint_open_attempts": 0}}
    started = common.clock(time.monotonic, result["timing_errors"], "start")
    cpu_start = common.clock(time.process_time, result["timing_errors"], "cpu_start")
    try:
        execute_controls(args, result)
        result["status"] = "passed"
        result["completed"] = True
    except Exception as error:
        result["status"] = "failed"
        result["exception"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    finally:
        try:
            freeze, after = common.read_source_freeze(args.freeze, args.freeze_sha256, result["trace"])
            result["source_after"] = after
            common.require(after == result["source_before"], "CONTROL_SOURCE_AFTER_CHANGED")
            common.read_pin({"path": args.request, "bytes": Path(args.request).stat().st_size,
                             "sha256": args.request_sha256}, result["trace"], 1024**2)
        except Exception as error:
            result["cleanup_errors"].append({"type": type(error).__name__, "message": str(error)})
        for key, begin, fn in (("wall_seconds", started, time.monotonic), ("own_cpu_seconds", cpu_start, time.process_time)):
            end = common.clock(fn, result["timing_errors"], key)
            value = None if begin is None or end is None else end-begin
            if value is not None and (not math.isfinite(value) or value < 0):
                result["timing_errors"].append({"point": key, "type": "InvalidInterval"})
                value = None
            result[key] = value
        if result["cleanup_errors"]:
            result["status"], result["completed"] = "failed", False
        result["groups_passed"] = sum(g["status"] == "passed" for g in result["groups"])
        common.write_json(out/"CONTROLS.private.json", result, common.init_trace())
    print(json.dumps({"status": result["status"], "groups": len(result["groups"]),
                      "groups_passed": result["groups_passed"], "assertions": len(result["assertions"])}))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
