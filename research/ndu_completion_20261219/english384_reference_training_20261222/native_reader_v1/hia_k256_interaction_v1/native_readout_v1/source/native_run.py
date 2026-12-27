"""One fixed native differential run; the child alone loads and calls the original ELF."""
import ctypes
import hashlib
import json
import os
import resource
import signal
import subprocess
import sys
import time
import warnings

SOURCE = "/home/qian/.cache/ndu-hia-k256-native-readout-282018-v1/source_v1"
sys.path.insert(0, SOURCE)
import native_support as s

COMMAND_STATE = {"launch_attempts": 0, "launched": 0, "last_batch": None}


def emit(value):
    print(json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")), flush=True)


def child(batch, freeze_sha, calls_sha, deadline):
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_CPU, (4, 4))
    host_libc = ctypes.CDLL(None, use_errno=True)
    prctl = host_libc.prctl
    prctl.argtypes = (ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong)
    prctl.restype = ctypes.c_int
    s.need(prctl(4, 0, 0, 0, 0) == 0 and prctl(3, 0, 0, 0, 0) == 0,
           "child_core_dumps_disabled_with_PR_SET_DUMPABLE")
    source_before = s.source_snapshot(freeze_sha, deadline)
    data, calls_pin = s.read(s.RUN + "/CALLS.json", 65536, deadline)
    s.need(calls_pin["sha256"] == calls_sha, "child_calls_pin")
    calls = s.decode(data)
    selected = calls["valid"] if batch == "valid" else [x for x in calls["invalid"] if x["id"] == batch]
    s.need(len(selected) == (145 if batch == "valid" else 1), "fixed_child_call_count")
    s.need(ctypes.sizeof(ctypes.c_uint64) == 8 and ctypes.sizeof(ctypes.c_void_p) == 8,
           "x86_64_uint64_pointer_ABI")
    target = s.INPUT + "/ORIGINAL_FINAL.elf"
    fd = s.open_regular(target)
    try:
        _, elf_pin = s.read_fd(fd, target, 13712, deadline,
                                  {k: s.PARENT_PINS["ORIGINAL_FINAL.elf"][k] for k in ("bytes", "sha256")})
        library = ctypes.CDLL("/proc/self/fd/%d" % fd, mode=os.RTLD_NOW | os.RTLD_LOCAL)
        function = getattr(library, "k256_j")
        function.argtypes = (ctypes.c_uint64, ctypes.c_uint64)
        function.restype = ctypes.c_uint64
        address = ctypes.cast(function, ctypes.c_void_p).value
        before = s.runtime_snapshot(deadline)
        loaded = [m for m in before["mappings"] if m["path"] == target]
        executable = [m for m in loaded if int(m["start"], 16) <= address < int(m["end"], 16)]
        s.need(len(executable) == 1 and executable[0]["permissions"] == "r-xp",
               "entry_is_in_exact_target_RX_mapping")
        mapping = executable[0]
        s.need(address == int(mapping["start"], 16) + 5319 - int(mapping["offset"], 16),
               "dynamic_export_exact_virtual_address_5319")
        s.need(all(not ("w" in m["permissions"] and "x" in m["permissions"]) for m in loaded),
               "no_target_WX_mapping")
        device = int(elf_pin["metadata"][0])
        device_text = "%02x:%02x" % (os.major(device), os.minor(device))
        s.need(all(int(m["inode"]) == int(elf_pin["metadata"][1]) and m["device"] == device_text
                   for m in loaded), "loaded_target_device_inode")
        stack_limit = resource.getrlimit(resource.RLIMIT_STACK)
        s.need(stack_limit[0] == resource.RLIM_INFINITY or stack_limit[0] >= 16384,
               "SysV_caller_stack_resource_lower_bound")
        emit({"event": "ready", "batch": batch, "source": source_before, "runtime": before,
              "elf": elf_pin, "entry": {"symbol": "k256_j", "address_hex": hex(address),
              "signature": "uint64_t(uint64_t,uint64_t)", "virtual_address": 5319},
              "rlimit_core": list(resource.getrlimit(resource.RLIMIT_CORE)),
              "rlimit_stack": list(stack_limit), "dumpable": 0, "host_control_prctl_calls": 2,
              "managed_read_bytes": s.READ_BYTES})
        for item in selected:
            s.guard(deadline)
            left, right = int(item["left"]), int(item["right"])
            s.need(str(left) == item["left"] and str(right) == item["right"], "canonical_uint64_decimal")
            s.need(type(left) is int and type(right) is int and 0 <= left <= s.U64 and 0 <= right <= s.U64,
                   "literal_uint64_arguments")
            emit({"event": "call_attempt", "case_id": item["id"],
                  "left_u64": str(left), "right_u64": str(right)})
            word = int(function(left, right))
            emit({"event": "call_return", "case_id": item["id"], "word_u64": str(word),
                  "signed_i64": str(s.signed_word(word))})
            s.need(batch == "valid", "out_of_domain_native_call_returned")
        after = s.runtime_snapshot(deadline)
        s.same_runtime(before, after)
        s.need(source_before == s.source_snapshot(freeze_sha, deadline), "child_source_changed")
        _, final_elf = s.read_fd(fd, target, 13712, deadline,
                                  {k: s.PARENT_PINS["ORIGINAL_FINAL.elf"][k] for k in ("bytes", "sha256")})
        s.need(final_elf == elf_pin, "retained_target_descriptor_changed")
        emit({"event": "complete", "batch": batch, "returned": len(selected), "runtime": after,
              "managed_read_bytes": s.READ_BYTES})
    finally:
        os.close(fd)


def command(batch, freeze_sha, calls_sha, deadline, capture_deadline):
    prefix = s.RUN + "/commands/" + batch
    argv = [s.PYTHON, "-I", "-S", "-B", "-u", SOURCE + "/native_run.py", "--child",
            batch, freeze_sha, calls_sha, repr(deadline)]
    s.write_json(prefix + ".argv.json", {"executable": s.PYTHON, "argv": argv, "cwd": s.ROOT})
    stdout = s.open_regular(prefix + ".stdout.jsonl", os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    stderr = s.open_regular(prefix + ".stderr.bin", os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    process, error, timed_out, rc = None, None, False, None
    started = time.monotonic()
    try:
        s.guard(deadline)
        environment = {"LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TZ": "UTC",
                       "PATH": "/usr/bin:/bin", "LD_PRELOAD": "", "LD_LIBRARY_PATH": "",
                       "LD_AUDIT": "", "LD_DEBUG": "", "LD_BIND_NOW": "1"}
        COMMAND_STATE["launch_attempts"] += 1
        COMMAND_STATE["last_batch"] = batch
        process = subprocess.Popen(argv, executable=s.PYTHON, stdin=subprocess.DEVNULL,
                                   stdout=stdout, stderr=stderr, cwd=s.ROOT, env=environment,
                                   close_fds=True, start_new_session=True)
        COMMAND_STATE["launched"] += 1
        allowance = min(8.0 if batch == "valid" else 3.0, deadline - time.monotonic())
        s.need(allowance > 0, "no_child_time_remaining")
        try:
            rc = process.wait(timeout=allowance)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGKILL)
            rc = process.wait(timeout=3)
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)[:2000]}
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            rc = process.wait(timeout=3)
    finally:
        os.close(stdout)
        os.close(stderr)
    reaped, group_absent, cleanup_error = False, False, None
    if process is not None and process.returncode is not None:
        try:
            os.waitpid(process.pid, os.WNOHANG)
        except ChildProcessError:
            reaped = True
        try:
            os.killpg(process.pid, 0)
        except ProcessLookupError:
            group_absent = True
        if not group_absent:
            try:
                os.killpg(process.pid, signal.SIGKILL)
                cleanup_end = min(capture_deadline, time.monotonic() + 1.0)
                while time.monotonic() < cleanup_end:
                    try:
                        os.killpg(process.pid, 0)
                    except ProcessLookupError:
                        group_absent = True
                        break
                    time.sleep(0.01)
                cleanup_error = "unexpected_remaining_process_group"
            except ProcessLookupError:
                group_absent = True
            except BaseException as exc:
                cleanup_error = type(exc).__name__ + ":" + str(exc)[:1000]
    receipt = dict(batch=batch, pid=None if process is None else process.pid,
                   returncode=rc, timed_out=timed_out, first_error=error, cleanup_error=cleanup_error,
                   wait_returned=process is not None and process.returncode is not None,
                   waitpid_ECHILD=reaped, process_group_absent=group_absent,
                   elapsed_seconds=time.monotonic() - started)
    s.write_json(prefix + ".receipt.json", receipt)
    out, out_pin = s.read(prefix + ".stdout.jsonl", 1 << 20, capture_deadline)
    _, err_pin = s.read(prefix + ".stderr.bin", 1 << 20, capture_deadline)
    events, parse_error = [], None
    try:
        lines = out.splitlines()
        s.need(len(lines) <= 400, "child_event_count_cap")
        for line in lines:
            events.append(s.decode(line))
        s.need(out.endswith(b"\n"), "complete_child_JSONL")
    except BaseException as exc:
        parse_error = {"type": type(exc).__name__, "message": str(exc)[:1000]}
    return {"receipt": receipt, "stdout": out_pin, "stderr": err_pin,
            "events": events, "parse_error": parse_error}


def accept_command(output, batch):
    r, events = output["receipt"], output["events"]
    s.need(not r["timed_out"] and r["first_error"] is None and r["cleanup_error"] is None and r["waitpid_ECHILD"] and
           r["process_group_absent"], "child_owner_failed:" + batch)
    s.need(r["returncode"] == (0 if batch == "valid" else -signal.SIGABRT),
           "native_child_exit:" + batch)
    s.need(output["parse_error"] is None and events and events[0].get("event") == "ready" and
           events[0].get("batch") == batch, "complete_loader_runtime_prefix")


def admit(deadline):
    s.need(sys.version_info[:3] == (3, 12, 3) and os.uname().machine == "x86_64",
           "original_python_and_x86_64_host")
    s.need(os.path.realpath(sys.executable) == os.path.realpath(s.PYTHON), "original_interpreter")
    s.need(not any(os.environ.get(k) for k in ("LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT")),
           "no_loader_interposition_environment")
    proof_bytes, _ = s.read(s.PARENT_PINS["proof/ARTIFACT_RESULT.json"]["path"], 184400,
                            deadline, s.PARENT_PINS["proof/ARTIFACT_RESULT.json"])
    proof = s.decode(proof_bytes)
    s.need(proof["ok"] and proof["complete"] and proof["status"] == "smt_validated",
           "accepted_181_proof_result")
    obligations = proof["obligations"]
    s.need(len(obligations) == 5 and
           [x["result"] for x in obligations[:4]] == ["sat", "unsat", "unsat", "unsat"] and
           obligations[4]["complete"] is True and obligations[4]["completed_subqueries"] == 177 and
           len(obligations[4]["subobligations"]) == 177 and
           all(x["result"] == x["expected"] == "unsat" for x in obligations[4]["subobligations"]),
           "retained_181_results_no_solver_rerun")
    s.need(proof["function"] == "k256_j" and proof["image_binding"] == s.IMAGE_BINDING,
           "same_proved_subject")
    s.need(proof["foreign_buffer_exports"] == [] and
           proof["claims"]["serialized_receipt_authorizes_execution"] is False,
           "proof_scope_and_new_execution_authorization_are_distinct")
    obj, _ = s.read(s.INPUT + "/ORIGINAL_OBJECT.o", 2040, deadline,
                    {k: s.PARENT_PINS["ORIGINAL_OBJECT.o"][k] for k in ("bytes", "sha256")})
    elf, _ = s.read(s.INPUT + "/ORIGINAL_FINAL.elf", 13712, deadline,
                    {k: s.PARENT_PINS["ORIGINAL_FINAL.elf"][k] for k in ("bytes", "sha256")})
    from hepta.hia_safe_core_elf import bind_final_artifact
    for name in ("hepta", "hepta.elf_shared_abi", "hepta.hia_safe_core_elf"):
        relative = "hepta/__init__.py" if name == "hepta" else name.replace(".", "/") + ".py"
        s.need(sys.modules[name].__file__ == SOURCE + "/" + relative, "original_private_ELF_binding_module")
    bound = bind_final_artifact(obj, elf, "k256_j")
    s.need(bound["binding"] == proof["image_binding"], "original_byte_binding_API_matches_proof")
    s.need(bound["entry"] == 1191 and bound["text_vaddr"] == 4128, "same_export_entry")
    s.need(bound["text"][1191:1258].hex() ==
           "554889e54881ec200000004c8b9c24000000004889f8488985e0ffffff4889f0488985e8ffffff"
           "488dbde0ffffff488db5f8ffffffe81ffbffff488b85f8ffffffc9c3", "two_argument_SysV_wrapper")
    return {"schema": "hepta.hia.k256-native-admission.v1", "binding": bound["binding"],
            "ISA": "x86_64", "ABI": "SysV AMD64 uint64_t(uint64_t,uint64_t)",
            "ELF": {"kind": "ET_DYN", "e_entry": 0, "export_vaddr": 5319, "export_bytes": 67},
            "proof_receipt_is_execution_authority": False, "new_execution": True,
            "compiler_calls": 0, "emitter_calls": 0, "solver_calls": 0,
            "host_uname": list(os.uname())}


def compare(outputs, calls, reference, deadline):
    expected = {x["id"]: x for x in reference}
    records, ready, managed = [], [], 0
    for index, output in enumerate(outputs):
        events = output["events"]
        ready.append(events[0])
        before = events[0]["runtime"]
        s.need(events[0]["rlimit_core"] == [0, 0] and events[0]["dumpable"] == 0 and
               events[0]["host_control_prctl_calls"] == 2, "no_core_dump")
        if index == 0:
            s.need(events[-1]["event"] == "complete" and events[-1]["returned"] == 145,
                   "valid_batch_completion")
            s.same_runtime(before, events[-1]["runtime"])
            body = events[1:-1]
            s.need(len(body) == 290, "145_exact_attempt_return_pairs")
            for item, attempt, returned in zip(calls["valid"], body[::2], body[1::2]):
                s.need(attempt == {"event": "call_attempt", "case_id": item["id"],
                                  "left_u64": str(item["left"]), "right_u64": str(item["right"])},
                       "native_arguments_equal_fixed_case")
                s.need(returned["event"] == "call_return" and returned["case_id"] == item["id"],
                       "native_return_identity")
                raw = int(returned["word_u64"])
                value = s.signed_word(raw)
                wanted = expected[item["id"]]["expected"]
                s.need(value == wanted and returned["signed_i64"] == str(value) and
                       raw == (wanted & s.U64), "integer_reference_mismatch:" + item["id"])
                records.append(dict(case_id=item["id"], expected_i64=str(wanted),
                                    actual_i64=str(value), word_u64=str(raw), passed=True))
            managed += events[-1]["managed_read_bytes"]
        else:
            item = calls["invalid"][index - 1]
            s.need(events[1:] == [{"event": "call_attempt", "case_id": item["id"],
                                  "left_u64": str(item["left"]), "right_u64": str(item["right"])}],
                   "aborted_call_exact_completed_prefix")
            s.need(output["receipt"]["returncode"] == -signal.SIGABRT, "bounds_SIGABRT")
            managed += events[0]["managed_read_bytes"]
            records.append(dict(case_id=item["id"], expected_signal="SIGABRT", passed=True))
    s.need(len(records) == 151 and len(ready) == 7, "all_fixed_native_cases")
    common = ready[0]["runtime"]
    union = common["files"]
    for entry in ready:
        s.need(entry["runtime"]["files"] == union and entry["runtime"]["origins"] == common["origins"],
               "same_observed_runtime_in_all_seven_children")
    after = {}
    for path, pin in union.items():
        _, after[path] = s.read(path, 32 << 20, deadline, pin, single_link=False)
    s.need(after == union, "all_child_runtime_files_final_identity")
    s.need(managed + s.READ_BYTES <= 520 << 20, "aggregate_managed_read_cap")
    return records, {"files_after": after, "child_count": 7,
                     "child_explicit_read_bytes": managed, "scope": "actual_loader_and_ctypes_runtime"}


def main(freeze_sha, start):
    deadline, final_deadline = start + 60.0, start + 105.0
    first_error, late_errors, outputs, completed, after = None, [], [], [], None
    before, source_before, counts = None, None, {"native_attempts": 0, "native_returns": 0, "bounds_aborts": 0}
    try:
        source_before = s.source_snapshot(freeze_sha, deadline)
        before = s.parent_snapshot(deadline)
        s.write_json(s.RUN + "/INPUTS_BEFORE.json", {"parent": before, "source": source_before})
        admission = admit(deadline)
        s.write_json(s.RUN + "/ADMISSION.json", admission)
        fixture, _ = s.read(s.INPUT + "/FIXED88_K256.json", 552838, deadline, s.FIXTURE_PIN)
        calls, expected = s.make_cases(fixture)
        call_pin = s.write_json(s.RUN + "/CALLS.json", calls)
        s.write_json(s.RUN + "/REFERENCE.json",
                     {"normalization": "left=l+8Q,right=r+8Q; return J encoded modulo 2^64",
                      "fixture_pin": s.FIXTURE_PIN, "valid": expected,
                      "finite_cases": {"saved": 88, "grid": 25, "signed_rounding": 32, "bounds": 6}})
        batches = ["valid"] + [x["id"] for x in calls["invalid"]]
        for batch in batches:
            output = command(batch, freeze_sha, call_pin["sha256"], deadline, final_deadline)
            outputs.append(output)
            counts["native_attempts"] += sum(isinstance(x, dict) and x.get("event") == "call_attempt" for x in output["events"])
            counts["native_returns"] += sum(isinstance(x, dict) and x.get("event") == "call_return" for x in output["events"])
            counts["bounds_aborts"] += int(output["receipt"]["returncode"] == -signal.SIGABRT)
            accept_command(output, batch)
            completed.append(batch)
        records, runtime = compare(outputs, calls, expected, deadline)
        s.write_json(s.RUN + "/COMPARISONS.json", {"records": records, "all_match": True})
        s.write_json(s.RUN + "/RUNTIME_FINAL.json", runtime)
        s.need(counts == {"native_attempts": 151, "native_returns": 145, "bounds_aborts": 6},
               "fixed_actual_count_identity")
        after = {"parent": s.parent_snapshot(deadline), "source": s.source_snapshot(freeze_sha, deadline)}
        s.need(before == after["parent"] and source_before == after["source"], "parent_and_source_preserved")
        s.write_json(s.RUN + "/INPUTS_AFTER.json", after)
        s.guard(deadline)
    except BaseException as exc:
        first_error = {"type": type(exc).__name__, "message": str(exc)[:2000]}
        if before is not None and after is None:
            try:
                after = {"parent": s.parent_snapshot(final_deadline),
                         "source": s.source_snapshot(freeze_sha, final_deadline)}
                s.write_json(s.RUN + "/INPUTS_AFTER.json", after)
                if before != after["parent"] or source_before != after["source"]:
                    late_errors.append("parent_or_source_identity_changed")
            except BaseException as late:
                late_errors.append(type(late).__name__ + ":" + str(late)[:1000])
    result = {"schema": "hepta.hia.k256-native-readout-result.v1",
              "passed": first_error is None and not late_errors, "first_error": first_error,
              "late_errors": late_errors, "completed_batches": completed, "counts": counts,
              "counts_scope": "parsed child-prefix markers; return markers and raw receipts are distinct evidence",
              "command_state": dict(COMMAND_STATE),
              "target_ELF_executed": True if counts["native_returns"] else
                  (None if COMMAND_STATE["launched"] else False),
              "elf_pin": {k: s.PARENT_PINS["ORIGINAL_FINAL.elf"][k] for k in ("bytes", "sha256")},
              "source_freeze_sha256": freeze_sha, "model_forwards": 0, "fits": 0, "solver_calls": 0,
              "compiler_calls": 0, "emitter_calls": 0, "F32_conversion_calls": 0,
              "scope": "finite actual execution of the original K256 shared ELF; not a whole actor or Cell run",
              "elapsed_before_final_outputs": time.monotonic() - start,
              "managed_parent_reads_before_final_outputs": s.READ_BYTES}
    s.write_json(s.RUN + "/RESULT.json", result)
    rows = []
    for directory, dirs, names in os.walk(s.RUN, followlinks=False):
        s.need(all(not os.path.islink(directory + "/" + d) for d in dirs), "no_output_directory_symlink")
        dirs.sort()
        for name in sorted(names):
            path = directory + "/" + name
            data, pin = s.read(path, 1 << 20, final_deadline)
            rows.append(dict(name=os.path.relpath(path, s.RUN), **pin))
    total = sum(x["bytes"] for x in rows)
    s.need(total <= 92 << 20 and len(rows) <= 36, "output_tree_caps")
    if result["passed"]:
        expected_names = {"INPUTS_BEFORE.json", "ADMISSION.json", "CALLS.json", "REFERENCE.json",
                          "COMPARISONS.json", "RUNTIME_FINAL.json", "INPUTS_AFTER.json", "RESULT.json"}
        for batch in ["valid"] + ["bounds_%02d" % i for i in range(6)]:
            for suffix in (".argv.json", ".stdout.jsonl", ".stderr.bin", ".receipt.json"):
                expected_names.add("commands/" + batch + suffix)
        s.need({x["name"] for x in rows} == expected_names, "all_36_payloads_before_manifest")
    s.write_json(s.RUN + "/OUTPUT_MANIFEST.json", {"schema": "hepta.hia.k256-native-output-manifest.v1",
                                                 "members": rows, "bytes_excluding_manifest": total})
    emit({"passed": result["passed"], "first_error": first_error, "counts": counts,
          "output_root": s.RUN, "output_members_including_manifest": len(rows) + 1,
          "target_ELF_sha256": result["elf_pin"]["sha256"]})
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "--child":
        try:
            child(sys.argv[2], sys.argv[3], sys.argv[4], float(sys.argv[5]))
        except BaseException as exc:
            emit({"event": "child_error", "type": type(exc).__name__, "message": str(exc)[:2000]})
            raise
    else:
        raise SystemExit("This module is launched only by the pinned materializer or the fixed child argv.")
