"""Independent saved ACT bytes under original Actions/systemd authority.

The mathematical and complete-buffer checks are unchanged from the local R0
reader. A successful result remains conditional on the external GitHub job and
immutable artifact upload/download checks; no unified-exec receipt is invented.
"""
import time
START = time.monotonic()
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import traceback
import zipfile

CHECKS = 0
OUT = None


def need(value, message):
    global CHECKS
    CHECKS += 1
    if not value:
        raise ValueError(message)


def strict(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "duplicate saved JSON key")
            out[key] = value
        return out
    def bad(value):
        raise ValueError("nonfinite saved JSON: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode()


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def bounded(path, limit):
    with open(path, "rb") as stream:
        raw = stream.read(limit + 1)
    need(len(raw) <= limit, "reader input bound")
    return raw


def save(path, value):
    raw = encode(value)
    need(len(raw) <= 4 << 20, "reader output bound")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def expired(signum, frame):
    raise TimeoutError("saved-byte reader wall deadline")


def original_cases(raw):
    need(pin(raw) == {"bytes": 951996,
         "sha256": "06cbb97cfd985a7cfab9cac7dcb951d8abcf5c10cda5eebc97d1cdd3f9822215"},
         "exact previous merged mathematical original")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        need(len(archive.infolist()) == 4 and archive.testzip() is None,
             "prior original CRC and member count")
        manifest = strict(archive.read("MANIFEST.json"))["files"]
        need({x["path"] for x in manifest} | {"MANIFEST.json"} == set(archive.namelist()),
             "prior manifest closed namespace")
        for row in manifest:
            need(pin(archive.read(row["path"])) == {"bytes": row["bytes"],
                 "sha256": row["sha256"]}, "prior manifest original member")
        lines = archive.read("MERGED_EXPECTED_CASES_R2.jsonl").splitlines(keepends=True)
    need(len(lines) == 8633 and all(x.endswith(b"\n") for x in lines), "all original case lines")
    return [(line, strict(line)) for line in lines]


def independent_layout(row):
    src = bytes.fromhex(row["source_hex"])
    out = bytes.fromhex(row["output_before_hex"])
    work = bytes.fromhex(row["workspace_before_hex"])
    canary = b"\xc7" * 32
    if row["layout"] == "disjoint":
        payloads = [src or b"\x5d", out or b"\x5d", work or b"\x5d"]
        original = [canary + x + canary for x in payloads]
        desired = [canary + (src or b"\x5d") + canary,
                   canary + (bytes.fromhex(row["output_after_hex"]) or b"\x5d") + canary,
                   canary + (bytes.fromhex(row["workspace_after_hex"]) or b"\x5d") + canary]
        ranges = [{"allocation": 0, "length": len(src), "offset": 32},
                  {"allocation": 1, "length": len(out), "offset": 32},
                  {"allocation": 2, "length": len(work), "offset": 32}]
    else:
        need(row["ordinal"] == 8632 and row["layout"] == "source_output_overlap",
             "only the frozen real ABI alias")
        origin = row["origin"]
        shared = bytes.fromhex(origin["shared_before_hex"])
        need(len(shared) == 104 and shared[:32] == src and shared[8:] == out and not work,
             "independently coherent alias bytes")
        need(origin["source_offset"] == 0 and origin["output_offset"] == 8 and
             origin["shared_allocation_bytes"] == 104, "original alias coordinates")
        original = [canary + shared + canary, canary + b"\x5d" + canary]
        desired = list(original)
        ranges = [{"allocation": 0, "length": 32, "offset": 32},
                  {"allocation": 0, "length": 96, "offset": 40},
                  {"allocation": 1, "length": 0, "offset": 32}]
    need([len(x) for x in original] == [len(x) for x in desired],
         "full owned-byte extent preservation")
    return original, desired, ranges


def check_runtime(saved, frozen, compiler_root, frozen_root, source_pins, compiler_rows):
    baseline = frozen["observation"]
    for key in ("python", "version", "implementation", "system", "machine",
                "byteorder", "pointer_bits", "long_bits", "flags", "affinity"):
        need(saved[key] == baseline[key], "saved runtime field " + key)
    need(saved["mappings"]["files"] == baseline["mappings"]["files"] and
         saved["mappings"]["deleted_mappings"] == [],
         "normal-phase mapped binaries")
    allowed = dict(frozen["stdlib"]["files"])
    for row in compiler_rows:
        allowed[str(Path(compiler_root) / row["path"])] = {
            "bytes": row["bytes"], "sha256": row["sha256"]}
    for path, identity in source_pins.items():
        allowed[str(Path(frozen_root) / path)] = identity
    for row in saved["loaded_modules"].values():
        need(row["path"] in allowed and
             {"bytes": row["bytes"], "sha256": row["sha256"]} == allowed[row["path"]],
             "saved loaded module catalog")


def read_ledger(archive, prefix, kind):
    ordinal = 0
    total = 0
    for shard in range(17):
        name = f"{prefix}/{kind}_{shard:02d}.jsonl"
        raw = archive.read(name)
        lines = raw.splitlines(keepends=True)
        expected_count = min(512, 8633 - shard * 512)
        need(len(lines) == expected_count, "fixed shard row count")
        for line in lines:
            need(len(line) <= 2048 and line.endswith(b"\n"), "full bounded capture line")
            value = strict(line)
            need(value["ordinal"] == ordinal, "complete unique capture ordinal")
            ordinal += 1
            total += len(line)
            yield value
    need(ordinal == 8633 and total <= 8633 * 2048, "complete ledger total")


def check_cgroup_observation(row, capture, group_path):
    filesystem_path = "/sys/fs/cgroup" + group_path
    def directory(value):
        need(type(value) is dict and set(value) == {"device", "inode", "type", "links"} and
             all(type(v) is int and v >= 0 for v in value.values()) and
             value["inode"] > 0 and value["type"] == 16384,
             "saved cgroup directory identity")
        return value["device"], value["inode"], value["type"]
    original = directory(capture["directory"])
    need(capture["original_path"] == group_path and
         capture["filesystem_path"] == capture["fd_link"] == filesystem_path and
         capture["captured_while_original_running"] is True,
         "original running cgroup descriptor capture")
    need(row["status"] == "observed" and row["original_path"] == group_path and
         row["filesystem_path"] == filesystem_path and
         row["captured_directory"] == capture["directory"] and
         row["original_group_empty"] is True and
         directory(row["descriptor_before"]) == directory(row["descriptor_after"]) == original,
         "same held original directory before and after")
    if row["mode"] == "removed_held_original":
        need(row["path_before"] is None and row["path_after"] is None and
             row["fd_link_before"] == row["fd_link_after"] == filesystem_path + " (deleted)" and
             not any(k in row for k in ("raw", "values", "event_file_before", "event_file_after",
                                        "event_path_before", "event_path_after")),
             "removed original kernel object, not a renamed or reused path")
    else:
        need(row["mode"] == "observed_held_original" and
             directory(row["path_before"]) == directory(row["path_after"]) == original and
             row["fd_link_before"] == row["fd_link_after"] == filesystem_path,
             "unreplaced original cgroup path")
        event = row["event_file_before"]
        need(type(event) is list and len(event) == 6 and
             all(type(x) is int for x in event) and event[1] > 0 and
             event[2] == 32768 and event[3] >= 0 and
             event == row["event_file_after"] == row["event_path_before"] == row["event_path_after"],
             "original regular event-file and path identity")
        need(type(row["raw"]) is str and row["raw"].isascii() and
             len(row["raw"].encode()) <= 4096, "complete bounded original event text")
        values = {}
        for line in row["raw"].splitlines():
            fields = line.split()
            need(len(fields) == 2 and fields[0] not in values and
                 fields[1].isascii() and fields[1].isdecimal(), "unambiguous saved cgroup events")
            values[fields[0]] = fields[1]
        need(values == row["values"] and values.get("populated") == "0",
             "original population explicitly observed empty")


def main():
    global OUT
    resource.setrlimit(resource.RLIMIT_CPU, (45, 50))
    resource.setrlimit(resource.RLIMIT_AS, (768 << 20, 768 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, expired)
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
    signal.setitimer(signal.ITIMER_REAL, max(.001, 60 - (time.monotonic() - START)))
    request_raw = bounded(sys.argv[1], 4 << 20)
    need(hashlib.sha256(request_raw).hexdigest() == sys.argv[2], "reader request pin")
    request = strict(request_raw)
    need(request["schema"] == "fee-act.native-actions-saved-review-request.r3", "reader request scope")
    OUT = Path(request["output"])
    OUT.mkdir(mode=0o700)
    control_raw = bounded(request["original_control"], 4 << 20)
    need(pin(control_raw) == request["original_control_pin"], "original execution control bytes")
    control = strict(control_raw)
    need(control["schema"] == "fee-act.actions-original-native-control.r3",
         "real Actions/systemd authority; no synthesized local tool receipt")
    context = control["actions"]
    need(context["repository"] == "TrillionniumFoundation/hepta-private-ci" and
         context["ref"] == "refs/heads/main" and context["event_name"] == "push" and
         context["run_attempt"] == "1" and context["run_id"].isascii() and
         context["run_id"].isdecimal() and
         len(context["sha"]) == 40 and
         all(c in "0123456789abcdef" for c in context["sha"]),
         "original Actions run identity and sole attempt")
    unit = "hepta-fee-act-r3-" + context["run_id"] + "-1"
    before, after = control["unit_before"], control["unit_after_main"]
    invocation = before["InvocationID"]
    need(len(invocation) == 32 and all(c in "0123456789abcdef" for c in invocation),
         "actual retained systemd invocation")
    group_path = "/system.slice/" + unit + ".service"
    need(before["Id"] == after["Id"] == unit + ".service" and
         before["Description"] == after["Description"] == control["description"] and
         after["InvocationID"] == invocation and before["ControlGroup"] == group_path and
         after["ControlGroup"] in (group_path, ""), "same original retained service")
    need(after["LoadState"] == "loaded" and after["RemainAfterExit"] == "yes",
         "retained original service metadata")
    need(before["MainPID"].isdecimal() and int(before["MainPID"]) > 0 and
         after["ExecMainPID"] == before["MainPID"] and after["MainPID"] == "0" and
         after["ActiveState"] == "active" and after["SubState"] == "exited" and
         after["Result"] == "success" and after["ExecMainCode"] == "1" and
         after["ExecMainStatus"] == "0" and control["main_pidfd_exited"] is True,
         "retained original main process exited zero")
    need(control["stop_returncode"] == 0 and control["cgroup_observed_empty"] is True and
         control["systemd_scope_closed"] is True,
         "original service stopped and original cgroup empty")
    limits = control["cgroup_limits"]
    need(limits == {"memory.max": "2147483648", "memory.swap.max": "0",
                    "pids.max": "64", "cpu.max": "200000 100000"},
         "actual aggregate memory/task/CPU-rate limits")
    need(control["native_stderr_text"] == "" and
         pin(control["native_stdout_text"].encode()) == control["native_stdout_pin"] and
         pin(control["native_stderr_text"].encode()) == control["native_stderr_pin"],
         "complete original parent standard streams")
    need(context["job"] == "native" and context["workflow_sha"] == context["sha"] and
         context["workflow_ref"] ==
         "TrillionniumFoundation/hepta-private-ci/.github/workflows/"
         "hepta-fee-act-native-actions-r3.yml@refs/heads/main",
         "exact reviewed Actions workflow")
    need(control.get("native_control_error") is None and
         control.get("service_cleanup_error") is None and
         control["service_start_result"]["exit_code"] == 0 and
         control["unit_before_creation"]["LoadState"] == "not-found" and
         control["unit_before_creation"]["MainPID"] == "0" and
         control["unit_before_creation"]["InvocationID"] == "",
         "one original service, no prior invocation or failed control")
    observations = {row["label"]: row for row in control["systemd_observations"]}
    need(len(observations) == len(control["systemd_observations"]),
         "unique original observation labels")
    for label, expected in (
            ("original_running_identity", before),
            (control["terminal_observation_label"], after),
            ("pre_stop_identity", control["unit_before_stop"]),
            ("after_stop_identity", control["unit_after_stop"])):
        row = observations[label]
        need(row["terminal"]["exit_code"] == 0 and row["terminal"]["error"] is None and
             row["terminal"]["original_leader_reaped"] is True and
             row["stderr_text"] == "" and
             pin(row["stdout_text"].encode()) == row["terminal"]["stdout"] and
             pin(row["stderr_text"].encode()) == row["terminal"]["stderr"],
             "original complete systemctl command receipt")
        parsed = {}
        for line in row["stdout_text"].splitlines():
            key, separator, value = line.partition("=")
            need(separator and key not in parsed, "original systemd property encoding")
            parsed[key] = value
        need(parsed == row["properties"] == expected, "raw systemd observation matches fields")
    pid_lines = [line.split(":", 1)[1].strip()
                 for line in control["pidfd_fdinfo_before"].splitlines()
                 if line.startswith("Pid:")]
    need(pid_lines == [before["MainPID"]] and
         control["native_process_cgroup"].splitlines() == ["0::" + before["ControlGroup"]],
         "original kernel task and exact cgroup membership")
    capture = control["cgroup_capture"]
    group_rows = control["cgroup_observations"]
    expected_labels = []
    if after["ControlGroup"] == "":
        expected_labels.append(control["terminal_observation_label"] + ".empty_control_group")
    expected_labels.append("before_stop")
    pre_stop = control["unit_before_stop"]
    need(pre_stop["ControlGroup"] in (group_path, ""), "only original or cleared terminal cgroup")
    for key in ("Id", "Description", "InvocationID", "ExecMainPID", "ExecMainCode",
                "ExecMainStatus", "MainPID", "ActiveState", "SubState",
                "Result", "RemainAfterExit", "LoadState"):
        need(pre_stop[key] == after[key], "same retained original terminal before stop")
    if pre_stop["ControlGroup"] == "":
        expected_labels.append("pre_stop_identity.empty_control_group")
    expected_labels.append("after_stop")
    need([r["label"] for r in group_rows] == expected_labels,
         "all original cgroup observations in their actual call order")
    for row in group_rows:
        check_cgroup_observation(row, capture, group_path)
    by_label = {r["label"]: r for r in group_rows}
    need(control["cgroup_before_stop"] == by_label["before_stop"] and
         control["cgroup_after_stop"] == by_label["after_stop"],
         "bound original before/after-stop group records")
    stopped = control["unit_after_stop"]
    need(stopped["Id"] == before["Id"] and stopped["ActiveState"] == "inactive" and
         stopped["MainPID"] == "0" and stopped["InvocationID"] in ("", invocation) and
         stopped["LoadState"] in ("loaded", "not-found"), "same service stopped")
    final_raw = bounded(request["original_final"], 4 << 20)
    need(pin(final_raw) == request["original_final_pin"], "original FINAL raw bytes")
    final = strict(final_raw)
    need(final["schema"] == "fee-act.native-final.r0" and final["status"] == "passed",
         "actual FINAL status")
    raw = bounded(request["original_archive"], 66 << 20)
    need(pin(raw) == request["original_archive_pin"] == final["archive"]["archive"],
         "original complete native archive identity")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        names = [i.filename for i in infos]
        need(len(names) == len(set(names)) and len(names) <= 512,
             "native archive unique bounded namespace")
        need(all(not i.is_dir() and i.file_size <= 8 << 20 and
                 i.compress_type == zipfile.ZIP_STORED for i in infos),
             "saved archive exact per-file and storage contract")
        need(sum(i.file_size for i in infos) <= 65 << 20 and archive.testzip() is None,
             "full native original size and CRC")
        manifest = strict(archive.read("ARCHIVE_MANIFEST.json"))["files"]
        need([r["path"] for r in manifest] + ["ARCHIVE_MANIFEST.json"] == names,
             "exact archive manifest membership/order")
        need(sum(r["bytes"] for r in manifest) <= 64 << 20, "raw corpus bound")
        for row in manifest:
            need(pin(archive.read(row["path"])) == {"bytes": row["bytes"],
                 "sha256": row["sha256"]}, "all saved original member hashes")
        need(not any(Path(name).name == "FAILURE.json" for name in names),
             "no parent/child failure marker")
        p_raw = archive.read("original_inputs/PROTOCOL_R0.private.json")
        need(pin(p_raw) == final["protocol"], "actual protocol pin")
        p = strict(p_raw)
        need(p["schema"] == "fee-act.native-protocol.r0", "original native protocol")
        env_raw = archive.read("original_inputs/FROZEN_ENVIRONMENT_R0.private.json")
        need(pin(env_raw) == p["environment"], "actual frozen environment")
        env = strict(env_raw)
        expected_input_names = {"original_inputs/" + name for name in p["files"]}
        expected_input_names |= {"original_inputs/PROTOCOL_R0.private.json",
                                 "original_inputs/FROZEN_ENVIRONMENT_R0.private.json"}
        need({name for name in names if name.startswith("original_inputs/")} == expected_input_names,
             "complete captured input namespace")
        for name, wanted in p["files"].items():
            need(pin(archive.read("original_inputs/" + name)) == wanted,
                 "captured immutable source/input")
        need(pin(bounded(__file__, 4 << 20)) == p["files"]["source/review_saved.py"],
             "this exact independent reader version")
        inventory_raw = archive.read("original_inputs/inputs/COMPILER_SOURCE_INVENTORY.json")
        inventory = strict(inventory_raw)
        compiler_rows = inventory["files"]
        need(inventory["revision"] == "dc7c2d68440cc030426054e19665b6f20a85290a" and
             len(compiler_rows) == 250 and sum(x["bytes"] for x in compiler_rows) == 3820564,
             "exact official hosted-package projection")
        expected_compiler = {r["path"]: {"bytes": r["bytes"], "sha256": r["sha256"]}
                             for r in compiler_rows}
        expected_compiler["SOURCE_COMPLETE_READBACK.json"] = pin(inventory_raw)
        need({name for name in names if name.startswith("official_compiler/")} ==
             {"official_compiler/" + name for name in expected_compiler},
             "complete250 official sources and original index")
        for row in compiler_rows:
            body = archive.read("official_compiler/" + row["path"])
            need(pin(body) == {"bytes": row["bytes"], "sha256": row["sha256"]},
                 "saved upstream SHA")
            need(hashlib.sha1(b"blob " + str(len(body)).encode() + b"\0" + body).hexdigest()
                 == row["git_blob"], "saved upstream Git blob")
        need(archive.read("official_compiler/SOURCE_COMPLETE_READBACK.json") == inventory_raw,
             "exact compiler inventory original bytes")
        expected_input_pins = dict(p["files"])
        expected_input_pins["PROTOCOL_R0.private.json"] = pin(p_raw)
        expected_input_pins["FROZEN_ENVIRONMENT_R0.private.json"] = pin(env_raw)
        for name in ("INPUTS_BEFORE.private.json", "INPUTS_AFTER_BUILD.private.json",
                     "INPUTS_AFTER.private.json", "child/INPUTS_BEFORE.private.json",
                     "child/INPUTS_AFTER.private.json"):
            need(strict(archive.read(name)) == expected_input_pins, "full saved input guard")
        for name in ("COMPILER_BEFORE.private.json", "COMPILER_AFTER_BUILD.private.json",
                     "COMPILER_AFTER.private.json", "ORIGINAL_COMPILER_AFTER.private.json",
                     "child/COMPILER_AFTER.private.json"):
            need(strict(archive.read(name)) == expected_compiler, "full saved compiler guard")
        compiler_root = str(Path(p["attempt_root"]) / "raw/official_compiler")
        for name in ("ENVIRONMENT_BEFORE.private.json", "ENVIRONMENT_AFTER_BUILD.private.json",
                     "ENVIRONMENT_AFTER.private.json", "child/ENVIRONMENT_BEFORE.private.json",
                     "child/ENVIRONMENT_AFTER.private.json"):
            check_runtime(strict(archive.read(name)), env, compiler_root,
                          p["frozen_root"], p["files"], compiler_rows)
        tool_request_raw = control["execution_request_original_text"].encode()
        need(pin(tool_request_raw) == control["execution_request_pin"], "original request text")
        execution = strict(tool_request_raw)
        need(encode(execution) == encode(control["execution_request"]),
             "exactly typed original request object")
        argv = [p["timeout"]["path"], "--signal=TERM", "--kill-after=5s", "280s",
                env["observation"]["python"]["path"], "-I", "-S", "-B",
                str(Path(p["frozen_root"]) / "source/run_native_once.py"),
                p["frozen_root"], pin(p_raw)["sha256"]]
        need(execution["schema"] == "fee-act.actions-native-process-request.r3" and
             execution["operation_key"] == p["operation_key"] and
             execution["protocol"] == pin(p_raw), "original unique Actions request binding")
        need(execution["native_argv"] == argv and execution["cwd"] == p["execution_cwd"] and
             execution["actions"] == context == p["actions"] and
             execution["environment"] == p["native_process_environment"],
             "exact original native process argv, cwd, run and environment")
        need(encode(strict(control["native_stdout_text"])) == encode(final),
             "actual original parent stdout FINAL")
        compiler_calls = strict(archive.read("COMPILER_CALLS.json"))
        counts = {"assemble_program": 1, "verify_program": 5,
                  "emit_program_machine": 2, "compile_program_machine": 1,
                  "build_program_machine": 0}
        wanted_counts = {n + s: v for n, v in counts.items()
                         for s in ("_entered", "_return_event")}
        wanted_counts["VM_function_entries"] = 0
        need(compiler_calls == wanted_counts, "exact observed official function ledger")
        need(archive.read("CANONICAL_CORE.json") ==
             archive.read("original_inputs/inputs/CANONICAL_CORE.json"),
             "original verified Core exact equality")
        canonical = strict(archive.read("CANONICAL_CORE.json"))
        graph = {"functions": len(canonical["functions"]),
                 "blocks": sum(len(f["blocks"]) for f in canonical["functions"]),
                 "ops_and_terminators": sum(len(b["ops"]) + 1
                     for f in canonical["functions"] for b in f["blocks"])}
        need(graph == {"functions": 23, "blocks": 173, "ops_and_terminators": 1253},
             "saved actual full Core graph")
        image = strict(archive.read("IMAGE_BEFORE_ASSERT.json"))
        receipt = strict(archive.read("BUILD_RECEIPT.private.json"))
        need(image["exports"] == receipt["exports"] == ["f0"] and
             image["foreign_buffer_exports"] == receipt["foreign_buffer_exports"] == [["f0", 97]],
             "exact hosted foreign export manifest")
        need(image["profile"] == receipt["profile"] ==
             "hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1",
             "original borrowed-byte profile")
        obj, so = archive.read("ACT_OBJECT.o"), archive.read("ACT_NATIVE.so")
        need(pin(obj) == image["object"] and hashlib.sha256(obj).hexdigest() ==
             receipt["object_sha256"], "actual generated object bytes")
        need(pin(so) == {"bytes": receipt["artifact_bytes"],
                        "sha256": receipt["artifact_sha256"]}, "actual native image bytes")
        for body, kind in ((obj, 1), (so, 3)):
            need(body[:6] == b"\x7fELF\x02\x01" and len(body) <= 4 << 20 and
                 struct.unpack_from("<H", body, 16)[0] == kind and
                 struct.unpack_from("<H", body, 18)[0] == 62, "ELF64 little x86-64 image")
        need(receipt["parent_death_guarded_linker"] is True and
             receipt["toolchain"]["path"] == p["linker"]["path"] and
             receipt["toolchain"]["sha256"] == p["linker"]["sha256"] and
             receipt["toolchain"]["mode"] == "gnu-ld", "actual pinned GNU toolchain")
        commands = strict(archive.read("LINK_COMMANDS.private.json"))
        need(len(commands) == 2, "exact two original linker processes")
        for row in commands:
            need(row["status"] == "completed" and type(row["returncode"]) is int and
                 row["returncode"] == 0 and row["stdout_complete"] is True and
                 row["stderr_complete"] is True, "actual original linker terminal")
            need(len(bytes.fromhex(row["stdout_hex"])) == row["stdout_total_bytes"] and
                 len(bytes.fromhex(row["stderr_hex"])) == row["stderr_total_bytes"],
                 "full original linker streams")
            need(row["process_guard"]["profile"] == "linux-pdeathsig-sigkill-exec-v1" and
                 row["process_guard"]["sha256"] ==
                 expected_compiler["hepta/hia_agent_exec.py"]["sha256"],
                 "exact original parent-death helper")
        child_request_raw = archive.read("CHILD_REQUEST.private.json")
        child_request = strict(child_request_raw)
        need(child_request["compiler_root"] == compiler_root and
             child_request["protocol_sha256"] == pin(p_raw)["sha256"] and
             child_request["artifact_pin"] == pin(so), "actual child input/artifact binding")
        child_intent = strict(archive.read("child/INTENT.private.json"))
        need(child_intent["request"] == pin(child_request_raw) and
             child_intent["planned_calls"] == 8633 and child_intent["warmup_calls"] == 0 and
             child_intent["automatic_retries"] == 0, "actual sole native batch intent")
        termination = strict(archive.read("CHILD_TERMINATION.private.json"))
        need(termination["exit_code"] == 0 and termination["reaped"] is True and
             termination["pidfd_bound"] is True and
             termination["descendant_isolation_qualified"] is False,
             "original child termination scope")
        need(pin(archive.read("CHILD_TERMINATION.private.json")) == final["child_termination"],
             "FINAL actual child receipt")
        mapping = strict(archive.read("child/SEALED_MAPPING_OBSERVATION.private.json"))
        need(mapping["artifact"] == pin(so) and
             mapping["loader"] == "official _sealed_native_functions" and
             mapping["binding_verified_before_first_call"] is True and
             type(mapping["actual_entry_address"]) is int and mapping["actual_entry_address"] > 0,
             "actual sealed-loader entry evidence")
        records = original_cases(archive.read("original_inputs/inputs/MATHEMATICAL_EXPECTATIONS_R2.zip"))
        actual_counts = {"entered": 0, "completed": 0, "success": 0, "core_refusal": 0,
                         "abi_extent": 0, "abi_alias": 0, "uncertain": 0, "unexpected": 0}
        groups, modes = {}, {}
        native_ns = 0
        intents = read_ledger(archive, "child/calls", "intent")
        returns = read_ledger(archive, "child/calls", "return")
        for ordinal, (line, row) in enumerate(records):
            need(row["ordinal"] == ordinal, "original mathematical ordinal")
            intent, observed = next(intents), next(returns)
            digest = hashlib.sha256(line).hexdigest()
            need(intent["expected_record_sha256"] == observed["expected_record_sha256"] == digest,
                 "every actual call binds its exact original expected line")
            before, wanted, ranges = independent_layout(row)
            need(intent["group"] == row["group"] and intent["layout"] == row["layout"] and
                 intent["ranges"] == ranges, "actual native layout and role")
            need(intent["owned_before_hex"] == [b.hex() for b in before],
                 "all actual owned before bytes")
            actual_counts["entered"] += 1
            need(type(observed["return_code"]) is int and
                 0 <= observed["return_code"] < 1 << 64 and
                 observed["return_code"] == row["expected_return_code"], "full packed u64 return")
            need(observed["owned_after_hex"] == [b.hex() for b in wanted],
                 "full output/source/dummy/redzone byte equality")
            actual_counts["completed"] += 1
            rc = observed["return_code"]
            category = {96: "success", 0xffffffff: "core_refusal",
                        1 << 32: "abi_extent", 4 << 32: "abi_alias",
                        0xfffffffd: "uncertain"}.get(rc, "unexpected")
            actual_counts[category] += 1
            need(type(observed["native_elapsed_ns"]) is int and observed["native_elapsed_ns"] >= 0,
                 "actual nonnegative native interval")
            native_ns += observed["native_elapsed_ns"]
            groups[row["group"]] = groups.get(row["group"], 0) + 1
            if rc == 96:
                output = bytes.fromhex(row["output_after_hex"])
                source = bytes.fromhex(row["source_hex"])
                need(len(output) == 96 and output[:8] == b"FEEOUTR1" and
                     output[8:16] == (1).to_bytes(8, "little"), "complete typed output header")
                need(output[16:32] == source[16:32], "exact qbits/fee echo")
                left, right, selected, mode = struct.unpack_from("<QQQQ", output, 32)
                need(1024 <= left <= right <= 130048 and right - left <= 1 and
                     selected in (left, right) and mode in range(4), "actual action/bracket domain")
                low = int.from_bytes(output[64:80], "little", signed=True)
                high = int.from_bytes(output[80:96], "little", signed=True)
                need(-(1 << 122) < low <= high < 1 << 122, "full signed Q128 interval")
                need((mode in (0, 1) and left == right == selected and low == high == 0)
                     or (mode == 2 and selected == left and high < 0)
                     or (mode == 3 and selected == right and low > 0), "strict action certificate")
                modes[str(mode)] = modes.get(str(mode), 0) + 1
            else:
                need(wanted == before, "all refusals keep every allocation unchanged")
        sentinel = object()
        need(next(intents, sentinel) is sentinel and next(returns, sentinel) is sentinel,
             "no extra hidden calls after ordinal8632")
        wanted_counts = {"entered": 8633, "completed": 8633, "success": 8591,
                         "core_refusal": 39, "abi_extent": 2, "abi_alias": 1,
                         "uncertain": 0, "unexpected": 0}
        need(actual_counts == wanted_counts and
             modes == {"0": 289, "1": 4, "2": 4148, "3": 4150},
             "complete native classification/mode counts")
        child = strict(archive.read("child/RESULT.json"))
        result = strict(archive.read("RESULT.json"))
        closed = strict(archive.read("CLOSED.json"))
        need(child["calls"] == result["native_calls"] == final["actual_native_calls"] == actual_counts,
             "all native count layers exactly match captures")
        need(child["groups"] == result["groups"] == groups and
             child["success_modes"] == result["success_modes"] == modes and
             child["native_elapsed_ns_sum"] == result["native_elapsed_ns_sum"] == native_ns,
             "all reported mode/group/cost aggregates")
        need(child["artifact"] == result["artifact"] == pin(so) and
             result["child_result"] == pin(archive.read("child/RESULT.json")),
             "result binds complete original child output")
        need(closed["result"] == final["result"] == pin(archive.read("RESULT.json")) and
             closed["native_calls"] == 8633 and
             closed["requires_original_outer_zero_and_final_and_archive_readback"] is True,
             "CLOSED is conditional on the original terminal")
        need(child["captures"] == {"intent": 8633, "return": 8633} and
             child["reference_calls"] == child["VM_calls"] == child["warmup_calls"] ==
             child["new_samples"] == child["fit_calls"] == child["owner_calls"] == 0,
             "no additional numerical/model/owner work")
        need(child["wall_seconds"] < 200 and child["CPU_seconds"] <= 180 and
             final["wall_seconds"] < 260 and final["parent_CPU_seconds"] <= 65,
             "saved actual time/CPU envelope")
        need(archive.read("CHILD_STDERR.txt") == b"" and
             strict(archive.read("CHILD_STDOUT.txt")) ==
             {"status": "passed", "calls": actual_counts}, "complete actual child streams")
        parent_files = {
            "INTENT.private.json", "INPUTS_BEFORE.private.json", "COMPILER_BEFORE.private.json",
            "ENVIRONMENT_BEFORE.private.json", "CORE_REPORT.json", "CANONICAL_CORE.json",
            "IMAGE_BEFORE_ASSERT.json", "ACT_OBJECT.o", "ACT_NATIVE.so",
            "BUILD_RECEIPT.private.json", "COMPILER_CALLS.json", "LINK_COMMANDS.private.json",
            "COMPILER_AFTER_BUILD.private.json", "INPUTS_AFTER_BUILD.private.json",
            "ENVIRONMENT_AFTER_BUILD.private.json", "CHILD_REQUEST.private.json",
            "CHILD_EXECUTION_REQUEST.private.json", "CHILD_STDOUT.txt", "CHILD_STDERR.txt",
            "CHILD_TERMINATION.private.json", "INPUTS_AFTER.private.json",
            "COMPILER_AFTER.private.json", "ORIGINAL_COMPILER_AFTER.private.json",
            "ENVIRONMENT_AFTER.private.json", "RESULT.json", "CLOSED.json"}
        child_files = {"INTENT.private.json", "INPUTS_BEFORE.private.json",
                       "ENVIRONMENT_BEFORE.private.json", "SEALED_MAPPING_OBSERVATION.private.json",
                       "INPUTS_AFTER.private.json", "COMPILER_AFTER.private.json",
                       "ENVIRONMENT_AFTER.private.json", "RESULT.json"}
        all_expected = parent_files | {"child/" + x for x in child_files}
        all_expected |= expected_input_names | {"official_compiler/" + n for n in expected_compiler}
        all_expected |= {f"child/calls/{k}_{i:02d}.jsonl"
                         for k in ("intent", "return") for i in range(17)}
        all_expected.add("ARCHIVE_MANIFEST.json")
        need(set(names) == all_expected, "complete actual corpus; no unaccounted artifacts")
        summary = {"schema": "fee-act.native-actions-independent-saved-review.r3", "status": "passed",
                   "checks": CHECKS, "original_native_service_exit_code": 0,
                   "actions": context, "original_systemd_invocation": invocation,
                   "prior_native_R0_raw_custody_lost": True,
                   "requires_external_Actions_job_and_artifact_acceptance": True,
                   "original_archive": pin(raw), "original_final": pin(final_raw),
                   "original_control": pin(control_raw),
                   "original_native_calls": actual_counts, "groups": groups,
                   "success_modes": modes, "actual_native_elapsed_ns_sum": native_ns,
                   "official_compiler_calls": compiler_calls, "graph": graph,
                   "all_8633_full_buffers_and_redzones_checked": True,
                   "mathematical_R0_timeout_preserved": True,
                   "mathematical_R1_suffix_dispatches": 0,
                   "mathematical_R2_prefix_suffix_merge_used": True,
                   "reference_calls_this_reader": 0, "native_calls_this_reader": 0,
                   "VM_calls_this_reader": 0, "new_samples": 0, "fit_calls": 0, "owner_calls": 0,
                   "scope": "Exact saved-byte equality for8633 fixed calls. The official hosted-direct compiler and captured runtime remain trusted components. This is not universal backend refinement, B3, native-source toolchain, owner adoption, or a new risk/benefit experiment."}
    summary["reader_wall_seconds"] = time.monotonic() - START
    summary["reader_CPU_seconds"] = time.process_time()
    summary["maximum_reader_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result_pin = save(OUT / "SAVED_REVIEW_RESULT_R3.json", summary)
    save(OUT / "CLOSED.json", {"schema": "fee-act.native-actions-saved-review-closed.r3",
                              "result": result_pin, "candidate_calls": 0})
    fd = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    need(time.monotonic() - START < 60, "saved reader final wall")
    print(encode({"status": "passed", "checks": CHECKS, "result": result_pin,
                  "candidate_calls": 0}).decode(), end="", flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        if OUT is not None:
            try:
                save(OUT / "FAILURE.json", {"type": type(error).__name__,
                     "message": str(error), "checks": CHECKS,
                     "traceback": traceback.format_exc(), "candidate_calls": 0})
            except BaseException:
                pass
        traceback.print_exc()
        raise SystemExit(1)
