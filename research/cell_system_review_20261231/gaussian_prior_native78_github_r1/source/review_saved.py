"""Read saved bytes only; no HIA import, native invocation or historical replay."""
import time
START = time.monotonic()
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import sys
import traceback
import zipfile

SCALAR_EXPORTS = ('add64', 'gm_history_valid', 'gm_sum_valid', 'gm_term', 'gp_div_normal', 'mish_log32_shrjam_r46_v1', 'mul64', 'multiply_high', 'pack64', 'shrjam')
ELF_EXPORTS = ('add64', 'f0', 'gm_history_valid', 'gm_sum_valid', 'gm_term', 'gp_div_normal', 'mish_log32_shrjam_r46_v1', 'mul64', 'multiply_high', 'pack64', 'shrjam')
BORROWED_EXPORTS = (('f0', 21073),)
EXPECTED_CALLS = {'assemble_program': 1, 'build_program_machine': 0, 'emit_program_machine': 2, 'compile_program_machine': 1, 'verify_program': 6}

C = None
OUT = None


def expire(signum, frame):
    raise TimeoutError("independent saved-reader wall")


def archive(path, expected):
    raw = C.read_regular(path, 66 << 20)
    C.need(C.pin(raw) == expected, "exact original stage ZIP")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info = z.infolist()
        names = [i.filename for i in info]
        C.need(len(names) == len(set(names)) <= 512 and
               all(not i.is_dir() and i.file_size <= 8 << 20 and not i.flag_bits & 1 for i in info) and
               sum(i.file_size for i in info) <= 65 << 20 and z.testzip() is None,
               "bounded complete original ZIP CRC")
        rows = C.strict_json(z.read("ARCHIVE_MANIFEST.json"))["files"]
        C.need(len(rows) + 1 == len(names) and
               {r["path"] for r in rows} | {"ARCHIVE_MANIFEST.json"} == set(names),
               "complete original member set")
        result = {}
        for row in rows:
            name = row["path"]
            C.relative_name(name)
            result[name] = z.read(name)
            C.need(C.pin(result[name]) == {k: row[k] for k in ("bytes", "sha256")},
                   "every original archive member")
    return result


def main():
    global C, OUT
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, expire)
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
    signal.setitimer(signal.ITIMER_REAL, max(.001, 60 - (time.monotonic() - START)))
    request_raw = Path(sys.argv[1]).read_bytes()
    if len(request_raw) > 65536 or hashlib.sha256(request_raw).hexdigest() != sys.argv[2]:
        raise ValueError("original saved-reader request")
    request = json.loads(request_raw)
    root = Path(request["frozen_root"])
    protocol_raw = (root / "PROTOCOL_R1.private.json").read_bytes()
    if len(protocol_raw) > 4 << 20 or hashlib.sha256(protocol_raw).hexdigest() != request["protocol"]["sha256"]:
        raise ValueError("exact protocol")
    protocol = json.loads(protocol_raw)
    helper = (root / "source/native_common.py").read_bytes()
    wanted = protocol["files"]["source/native_common.py"]
    if len(helper) != wanted["bytes"] or hashlib.sha256(helper).hexdigest() != wanted["sha256"]:
        raise ValueError("helper before import")
    sys.path.insert(0, str(root / "source"))
    import native_common
    C = native_common
    from case_io import read_reference
    from call_layout import layout
    OUT = Path(request["output"])
    OUT.mkdir(mode=0o700)
    work = Path(request["work"])
    before = C.guard_inputs(root, protocol, request["protocol"])
    C.save(OUT / "SOURCE_BEFORE.private.json", before)
    C.need(protocol["compile_contract"] == {
        "scalar_exports": list(SCALAR_EXPORTS), "ELF_exports": list(ELF_EXPORTS),
        "borrowed_exports": [list(pair) for pair in BORROWED_EXPORTS],
        "parent_death_guard": True, "API_sequence": "verify_emit_guarded_compile"} and
        protocol["compile_call_counts"] == EXPECTED_CALLS,
        "exact R4 official API and complete scalar/borrowed export contract")
    standards, calls, unused = read_reference(root, protocol)
    stage = work / "stages/native"
    closed_raw = C.read_regular(stage / "CLOSED.json", 4 << 20)
    C.need(C.pin(closed_raw) == request["native_closed"], "original native closure")
    closed = C.strict_json(closed_raw)
    originals = archive(stage / "STAGE_RAW.zip", closed["archive"]["archive"])
    C.need(C.pin(originals["RESULT.json"]) == closed["result"] and
           not (stage / "FAILURE.json").exists(), "original result with no late failure")
    result = C.strict_json(originals["RESULT.json"])
    C.need(result["native_calls"] == {"entered": 78, "completed": 78, "success": 28,
           "core_refusal": 38, "abi_extent": 3, "abi_null": 3, "abi_overflow": 3,
           "abi_alias": 3}, "all original counters")
    controls = {}
    for name in ("compile", "native"):
        control = C.strict_json(C.read_regular(work / "services" / name /
                                               "ORIGINAL_CONTROL.private.json", 4 << 20))
        terminal = control["unit_after_main"]
        C.need(control["systemd_scope_closed"] is True and
               control["cgroup_observed_empty"] is True and
               control["main_pidfd_exited"] is True and
               not control.get("service_cleanup_error") and
               terminal["ExecMainCode"] == "1" and terminal["ExecMainStatus"] == "0" and
               terminal["ExecMainPID"] == control["unit_before"]["MainPID"] and
               terminal["InvocationID"] == control["invocation"] and
               control["cgroup_before_stop"]["original_group_empty"] is True,
               "held original service terminal and empty group")
        controls[name] = C.file_pin(work / "services" / name / "ORIGINAL_CONTROL.private.json")
    comp_closed = C.strict_json(C.read_regular(work / "stages/compile/CLOSED.json"))
    compiled = archive(work / "stages/compile/STAGE_RAW.zip", comp_closed["archive"]["archive"])
    comp = C.strict_json(compiled["RESULT.json"])
    C.need(C.pin(compiled["RESULT.json"]) == comp_closed["result"] and
           C.pin(compiled["PRIOR_MIGRATION.so"]) == C.pin(originals["COMPILED_ELF.so"]) ==
           comp["artifact"] and not (work / "stages/compile/FAILURE.json").exists(),
           "original compile closure and same complete ELF")
    receipt = C.strict_json(compiled["BUILD_RECEIPT.private.json"])
    core_report = C.strict_json(compiled["CORE_REPORT.json"])
    canonical = C.strict_json(compiled["CANONICAL_CORE.json"])
    links = C.strict_json(compiled["LINK_COMMANDS.private.json"])
    C.need("exports" not in canonical and
           core_report["normalization"]["public_scalar_entrypoints"] == list(SCALAR_EXPORTS) and
           comp["scalar_exports"] == list(SCALAR_EXPORTS) and
           comp["ELF_exports"] == receipt["exports"] ==
           receipt["binary_inventory"]["dynamic_exports"] == list(ELF_EXPORTS) and
           comp["borrowed_exports"] == receipt["foreign_buffer_exports"] ==
           [list(pair) for pair in BORROWED_EXPORTS] and
           receipt["binary_inventory"]["source_exports_rechecked"] is True and
           comp["official_API_sequence"] == "verify_emit_guarded_compile" and
           comp["parent_death_guarded_linker"] is
           receipt["parent_death_guarded_linker"] is True and
           C.pin(compiled["PRIOR_MIGRATION.so"]) ==
           {"bytes": receipt["artifact_bytes"], "sha256": receipt["artifact_sha256"]},
           "saved full object/shared export and exact ELF identity")
    C.need(len(links) == 2 and all(
        x["status"] == "completed" and x["returncode"] == 0 and
        x["stdout_complete"] and x["stderr_complete"] and
        x["process_guard"]["profile"] == "linux-pdeathsig-sigkill-exec-v1"
        for x in links), "both original guarded linker command receipts")
    for fn, count in EXPECTED_CALLS.items():
        C.need(comp["compiler_calls"][fn + "_entered"] ==
               comp["compiler_calls"][fn + "_return_event"] == count, "official original count")
    actual_capture = {n for n in originals if n.startswith("calls/")}
    expected_capture = {f"calls/{i:03d}.{suffix}" for i in range(78)
                        for suffix in ("intent.private.json", "return.json")}
    C.need(actual_capture == expected_capture, "156 unique complete original call records")
    positive, groups, accepted_positive_comparisons, native_ns = {}, {}, 0, 0
    for call in calls:
        ordinal = call["ordinal"]
        standard = standards[call["standard_index"]]
        before_bytes, wanted, ranges, status = layout(standard, call)
        intent = C.strict_json(originals[f"calls/{ordinal:03d}.intent.private.json"])
        returned = C.strict_json(originals[f"calls/{ordinal:03d}.return.json"])
        C.need(intent["ordinal"] == returned["ordinal"] == ordinal and
               intent["id"] == returned["id"] == call["id"] and
               intent["layout"] == call and intent["ranges"] == ranges and
               intent["owned_before_hex"] == [v.hex() for v in before_bytes] and
               intent["expected_return"] == returned["return"] == status and
               returned["owned_after_hex"] == [v.hex() for v in wanted],
               "exact original intent/return/all owned bytes")
        C.need(type(returned["native_elapsed_ns"]) is int and returned["native_elapsed_ns"] >= 0,
               "actual invocation duration")
        native_ns += returned["native_elapsed_ns"]
        if status == 17648:
            r = ranges[1]
            output = wanted[r["allocation"]][r["offset"]:r["offset"] + r["length"]]
            C.need(output.hex() == standard["output_after_hex"], "all output bytes")
            if call["group"] == "standard":
                accepted_positive_comparisons += 1
                positive[call["standard_index"]] = output
            elif call["group"] == "repeat":
                C.need(positive[call["standard_index"]] == output, "original deterministic repeat")
        groups[call["group"]] = groups.get(call["group"], 0) + 1
    C.need(groups == {"standard": 51, "repeat": 13, "abi": 12, "adjacency": 2} and
           accepted_positive_comparisons == 13 and native_ns == result["native_elapsed_ns_sum"], "complete totals")
    C.need(before == C.guard_inputs(root, protocol, request["protocol"]), "frozen inputs unchanged")
    C.need(not any(name.startswith("hepta.") for name in sys.modules), "reader imported no Hepta")
    report = {"schema": "hepta.prior-migration.saved-review.r1", "status": "passed",
              "original_native_calls": 78, "actual_new_native_calls": 0,
              "original_compile_controls": controls, "original_native_closed": request["native_closed"],
              "accepted_reference_positive_comparisons": accepted_positive_comparisons, "saved_records_checked": 156,
              "full_backing_and_redzones": True, "fresh_history_bit_replay": False,
              "shared_layout_checker_not_independent_of_child": True,
              "original_independent_reference_previously_reviewed": True,
              "actual_new_reference_evaluations": 0,
              "scalar_exports": list(SCALAR_EXPORTS), "ELF_exports": list(ELF_EXPORTS),
              "borrowed_exports": [list(pair) for pair in BORROWED_EXPORTS],
              "official_API_sequence": "verify_emit_guarded_compile",
              "parent_death_guarded_linker": True,
              "owner_operations": 0, "new_statistical_samples": 0}
    C.save(OUT / "RESULT.json", report)
    pin = C.file_pin(OUT / "RESULT.json")
    C.save(OUT / "CLOSED.json", {"result": pin, "new_native_calls": 0})
    C.fsync_directory(OUT)
    C.need(time.monotonic() - START < 60, "saved-reader final wall")
    print(C.encode({"status": "passed", "result": pin}).decode(), end="", flush=True)
    C.need(time.monotonic() - START < 60, "saved-reader wall after stdout")


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        if C is not None and OUT is not None:
            try:
                C.save(OUT / "FAILURE.json", {"type": type(error).__name__, "message": str(error),
                                             "traceback": traceback.format_exc()})
            except BaseException:
                pass
        traceback.print_exc()
        raise SystemExit(1)
