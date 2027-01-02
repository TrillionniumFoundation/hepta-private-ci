"""Read-only audit of the original failed gate's complete standard stream.

The original gate stays failed. This reader never calls a compiler, candidate,
VM, native library, service or business owner. It imports only the byte-pinned
independent saved reader, and does not call that reader's incorrect aggregate
count assertion. All new expectations are fixed by the separate tally proof.
"""
from __future__ import annotations

import argparse
import ast
import collections
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile

MIB = 1 << 20
BAD, UNIT = 0xFFFFFFFF, 0xFFFFFFFE
STANDARD_COUNT = 395573
FAMILIES = {
    1: {128: 393212, UNIT: 4},
    2: {UNIT: 2010},
    3: {128: 34, UNIT: 3, BAD: 1},
    4: {128: 3, UNIT: 2, BAD: 1},
    5: {BAD: 11},
    6: {128: 279},
    7: {BAD: 13},
}
TOTALS = {128: 393528, UNIT: 2019, BAD: 26}
READER_SHA = "29579b2a484e5a29d80dbf4b030fec7dcc1ccacdeac1ca80a9b6f9e09da679bc"
OLD_PROTOCOL_SHA = "7f76f31821d20e7b5f1e55d08843ba9f228bb9c1f15d8773976042dac79dcb87"
START = time.monotonic()


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def decode(data):
    return json.loads(data, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def identity(data):
    return {"bytes": len(data), "sha256": sha(data)}


def stable_bytes(path, cap):
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
            "ordinary bounded original: " + path.name)
    key = lambda value: (value.st_dev, value.st_ino, value.st_size,
                         value.st_mtime_ns, value.st_ctime_ns)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        opened = os.fstat(stream.fileno())
        data = stream.read(cap + 1)
        ended = os.fstat(stream.fileno())
    require(key(before) == key(opened) == key(ended) == key(path.lstat())
            and len(data) == before.st_size, "original changed during read")
    return data


def original_tool_result(data):
    value = decode(data)
    if value.get("status") == "fulfilled":
        value = value["value"]
    if value.get("structuredContent") is not None:
        return value["structuredContent"]
    return decode("\n".join(row["text"] for row in value["content"] if row["type"] == "text"))


def load_independent_reader(path):
    data = stable_bytes(path, MIB)
    require(len(data) == 22107 and sha(data) == READER_SHA, "exact original independent reader")
    tree = ast.parse(data, filename="original_independent_reader.py")
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            modules.add(node.module)
    require(modules == {"__future__", "argparse", "collections", "fractions", "hashlib",
                        "io", "json", "os", "pathlib", "struct", "zipfile"},
            "only frozen reader stdlib imports")
    spec = importlib.util.spec_from_file_location("original_saved_reader_frozen", path)
    require(spec is not None and spec.loader is not None, "reader module specification")
    reader = importlib.util.module_from_spec(spec)
    exec(compile(data, str(path), "exec"), reader.__dict__)
    require(reader.ROW.size == 416, "record layout")
    return reader


def audit_standard(archive, reader, wanted):
    counts, families = collections.Counter(), collections.defaultdict(collections.Counter)
    digest = hashlib.sha256()
    total = native_ns_sum = native_ns_max = number = 0
    witnesses = []
    with archive.open("partial/evidence/STANDARD_RECORDS.bin") as stream:
        for sequence, (family, local, source) in enumerate(reader.requests()):
            data = stream.read(416)
            require(len(data) == 416, "truncated record " + str(sequence))
            digest.update(data)
            total += len(data)
            (seq, fam, loc, bits, expected_abi, recorded_core, actual_source,
             actual_output, actual_work, zones, raw, elapsed_ns) = reader.ROW.unpack(data)
            label = "record " + str(sequence)
            require((seq, fam, loc) == (sequence, family, local), label + " exact identity")
            require(bits == int.from_bytes(source[56:64], "little"), label + " original input bits")
            core, output, work = reader.expected_complete(source)
            require((expected_abi, recorded_core, raw) == (0, core, core), label + " independent status")
            require((actual_source, actual_output, actual_work) == (source, output, work),
                    label + " all complete original buffers")
            require(zones == bytes([0xD3]) * 96, label + " all six redzones")
            require(0 <= elapsed_ns < (1 << 64), label + " duration representation")
            counts[core] += 1
            families[family][core] += 1
            number += 1
            native_ns_sum += elapsed_ns
            native_ns_max = max(native_ns_max, elapsed_ns)
            if family == 3 and local == 35:
                require(bits == 0x3FEFFFFFFFFFFFFF and core == UNIT, "preproved omitted UNIT witness")
                witnesses.append({"sequence": sequence, "family": family, "local": local,
                                  "bits_hex": format(bits, "016x"), "status": core,
                                  "record_sha256": sha(data)})
        require(stream.read(1) == b"", "trailing standard records")
    require(number == STANDARD_COUNT and total == 164558368, "complete original standard panel")
    require(dict(counts) == TOTALS and {k: dict(v) for k, v in families.items()} == FAMILIES,
            "mathematically predeclared family counts")
    require(len(witnesses) == 1, "unique indexed high-exponent witness")
    actual = {"bytes": total, "sha256": digest.hexdigest()}
    require(actual == wanted, "entire standard record identity")
    require(native_ns_sum < 360 * 10**9, "original serial call wall within original phase limit")
    return {"records": number, "record_file": actual,
            "family_return_counts": {k: dict(v) for k, v in families.items()},
            "return_counts": dict(counts), "all_source_output_work_redzone_bytes_exact": True,
            "all_statuses_independently_recomputed": True, "omitted_UNIT_witness": witnesses[0],
            "observed_ABI_wall_ns_sum": native_ns_sum, "observed_ABI_wall_ns_max": native_ns_max,
            "timing_excludes_reference_allocation_capture_serialization": True}


def audit_compiler_and_failure(archive, old_protocol):
    prefix = "partial/evidence/"
    get = lambda name: decode(archive.read(prefix + name))
    failure = get("FAILURE.json")
    require(failure["error"] == "RuntimeError('standard success/refusal totals')", "original sole driver failure")
    require(failure["calls"] == {"native_entered": STANDARD_COUNT, "native_returned": STANDARD_COUNT,
                                 "special_saved": 0, "standard_saved": STANDARD_COUNT}, "original call frontier")
    require(failure["pending_native_frontier_not_retried"] is True, "original no-replay marker retained")
    attempt = get("ATTEMPT.json")
    require(attempt == {"protocol_sha256": OLD_PROTOCOL_SHA, "automatic_retry": False,
                        "random_samples": 0, "fit_calls": 0, "business_adoptions": 0,
                        "official_VM": 0}, "original attempt scope")
    require(sha(archive.read(prefix + "EXECUTION_PROTOCOL.json")) == OLD_PROTOCOL_SHA,
            "original executed protocol")
    source_rows = get("SOURCE_INPUTS.json")["files"]
    sources = {row["path"]: row for row in source_rows}
    require(len(sources) == len(source_rows) and set(sources) == set(old_protocol["inputs"]),
            "original source snapshot namespace")
    for name, row in sources.items():
        require(set(row) == {"path", "bytes", "sha256", "content"} and type(row["content"]) is str,
                "literal original source row")
        data = row["content"].encode()
        require(identity(data) == old_protocol["inputs"][name] ==
                {"bytes": row["bytes"], "sha256": row["sha256"]}, "original source identity")
        require(data == archive.read("inputs/source/" + name), "literal source equals used input")
    core_data = archive.read(prefix + "CANONICAL_CORE.json")
    core = decode(core_data)
    require(core["schema"] == "hepta.hia.program.v9" and core["module"] == "gaussian_probability_q16_r0",
            "original official Core identity")
    require([f["name"] for f in core["functions"]] == ["f0", "q16_validate"] and
            sum(len(f["blocks"]) for f in core["functions"]) == 11 and
            sum(len(b["ops"]) + 1 for f in core["functions"] for b in f["blocks"]) == 204,
            "original exact graph")
    stack, counts, previous = [], collections.Counter(), -1
    trace = get("COMPILER_METHOD_TRACE.json")
    require(type(trace) is list and 0 < len(trace) <= 128, "bounded original method trace")
    for event in trace:
        require(set(event) == {"method", "event", "elapsed_seconds"}, "original trace fields")
        name, phase, elapsed = event["method"], event["event"], event["elapsed_seconds"]
        require(name in {"assemble_program", "verify_program", "emit_program_machine", "compile_program_machine"}
                and phase in {"call", "return"}, "original method domain")
        require(type(elapsed) in (int, float) and previous <= elapsed < 540, "original event order")
        previous = elapsed
        if phase == "call":
            stack.append(name)
        else:
            require(stack and stack.pop() == name, "original nested method balance")
        counts[name + "_" + phase] += 1
    wanted = {name + "_" + phase: count
              for name, count in (("assemble_program", 1), ("verify_program", 5),
                                  ("emit_program_machine", 2), ("compile_program_machine", 1))
              for phase in ("call", "return")}
    require(not stack and dict(counts) == wanted == failure["compiler_method_counts"], "all original compiler events")
    commands = get("LINK_COMMANDS.private.json")
    require(type(commands) is list and len(commands) == 2 and commands[0]["argv"][1:] == ["--version"],
            "two original linker calls")
    require(all(c["status"] == "completed" and c["returncode"] == 0 and
                c.get("process_guard", {}).get("profile") == "linux-pdeathsig-sigkill-exec-v1"
                for c in commands), "original linker closure")
    build = get("BUILD_RECEIPT.private.json")
    require(build["ok"] is True and build["status"] == "native_emitted_not_executed" and
            build["claims"]["native_execution_qualified"] is False and
            build["profile"] == "hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1" and
            build["exports"] == ["f0"] and build["foreign_buffer_exports"] == [["f0", 128]],
            "original build receipt does not itself certify execution")
    artifact = identity(archive.read(prefix + "converter.so"))
    require(artifact == {"bytes": 21944, "sha256": "e3ca20e368edc0d7e17f01b52cd3e4f8b0d478ab6c2c2a90c7c9274037f433b6"}
            == {"bytes": build["artifact_bytes"], "sha256": build["artifact_sha256"]}, "original artifact bytes")
    require(build["object_sha256"] == sha(archive.read(prefix + "MACHINE_OBJECT.o")) and
            build["core_sha256"] == sha(core_data), "original object and Core binding")
    batches = [decode(line) for line in archive.read(prefix + "BATCH_INTENTS.jsonl").splitlines()]
    starts = list(range(0, STANDARD_COUNT, 1024))
    require(len(batches) == len(starts) == 387, "all original pre-call batch intents")
    for row, start in zip(batches, starts):
        require(row == {"first": start, "maximum_last": min(start + 1023, STANDARD_COUNT - 1),
                        "previous_saved": start, "native_entered": start}, "batch frontier continuity")
    return {"artifact": artifact, "compiler_method_counts": dict(counts),
            "compiler_events": len(trace), "linker_processes": 2, "batch_intents": 387,
            "original_calls": failure["calls"], "original_failure_preserved": failure["error"]}


def audit_saved_guards(archive, binding, compiler_result):
    get = lambda name: decode(archive.read("inputs/" + name))
    env, helper, cache, inventory = (get(name) for name in (
        "ENVIRONMENT_OBSERVATION.json", "HELPER_STARTUP_OBSERVATION.json",
        "BYTECODE_OBSERVATION.json", "COMPILER_SOURCE_INVENTORY.json"))
    approved = {}

    def add(row, path=None):
        key = path if path is not None else row["resolved"]
        actual = {"bytes": row["bytes"], "sha256": row["sha256"]}
        require(key not in approved or approved[key] == actual, "consistent approved file identity")
        approved[key] = actual

    add(env["python"]["executable"])
    for field in ("loaded_runtime_files", "mapped_binary_files", "linker_dependencies",
                  "complete_stdlib_py_and_extension_inventory"):
        for row in env[field]:
            add(row)
    for field in ("loaded_runtime_files", "mapped_binary_files", "site_pth_files"):
        for row in helper[field]:
            add(row)
    for row in cache["cache_candidates"] + cache["python_path_archives"]:
        if row["exists"]:
            add(row)
    for row in inventory["files"]:
        add(row, binding["compiler"]["path"].rstrip("/") + "/" + row["path"])
    input_root = binding["execution_identity"]["cwd"] + "/gaussian_probability_q16_r0/inputs/"
    for name, row in binding["files"].items():
        add(row, input_root + name)
    artifact_path = binding["execution_identity"]["cwd"] + "/gaussian_probability_q16_r0/attempt/evidence/converter.so"
    artifact = compiler_result["artifact"]
    reports = {}
    expected_compiler = {key: binding["compiler"][key] for key in ("bytes", "commit", "files", "inventory_sha256")}
    for phase in ("INPUT_ENVIRONMENT_BEFORE", "INPUT_ENVIRONMENT_AFTER"):
        report = decode(archive.read("custody/" + phase + ".private.json"))
        require(report["phase"] == phase and report["payloads"] == binding["files"] and
                report["compiler"] == expected_compiler, "original full source guard " + phase)
        actual = report["environment"]
        require(actual["python"] == env["python"] and actual["platform"] == env["platform"] and
                actual["affinity"] == env["affinity"] and actual["stdlib_files"] == 677 and
                actual["cache_candidates"] == 629 and actual["existing_cache_files"] == 628 and
                actual["original_helper_flags"] == helper["flags"] and
                actual["empty_driver_bytecode_prefix"] is True, "original runtime summary " + phase)
        local = dict(approved)
        if phase.endswith("AFTER"):
            require(actual["native_artifact"] == {"path": artifact_path, "resolved": artifact_path, **artifact},
                    "only original artifact admitted after execution")
            local[artifact_path] = artifact
        else:
            require(actual["native_artifact"] is None, "no original candidate before compilation")
        require(len(actual["loaded_files"]) <= 512 and len(actual["mapped_files"]) <= 128,
                "bounded original saved runtime observations")
        for row in actual["loaded_files"] + actual["mapped_files"]:
            require(row["resolved"] in local and
                    {"bytes": row["bytes"], "sha256": row["sha256"]} == local[row["resolved"]],
                    "every original loaded/mapped file bound " + phase)
        reports[phase] = {"loaded_files": len(actual["loaded_files"]),
                          "mapped_files": len(actual["mapped_files"]),
                          "elapsed_seconds": report["elapsed_seconds"]}
    launcher = decode(archive.read("custody/GUARDED_LAUNCHER_RESULT.json"))
    require(launcher["candidate_driver_executions"] == 1 and launcher["after_guard_error"] is None and
            launcher["success_pending_outer"] is False and
            launcher["driver_error"]["error"] == "standard success/refusal totals",
            "original driver failure and completed after-guard")
    return {"before_after": reports, "after_guard_error": None,
            "original_driver_executions": 1, "original_launcher_cost": {
                name: launcher[name] for name in ("process_cpu_seconds_cumulative",
                "children_cpu_seconds_cumulative", "wall_through_after_guard_seconds")}}


def write_new(path, value):
    data = canonical(value)
    require(len(data) <= MIB, "reader result size")
    with Path(path).open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def audit(args, protocol):
    raw = stable_bytes(args.archive, 31 * MIB)
    require(identity(raw) == protocol["original_archive"], "complete original archive")
    outer_raw, status_raw = (stable_bytes(path, 2 * MIB) for path in (args.outer, args.status))
    require(identity(outer_raw) == protocol["original_outer"] and
            identity(status_raw) == protocol["original_operator_status"], "original terminal identities")
    outer, status = decode(outer_raw), original_tool_result(status_raw)
    require(status["job_id"] == protocol["original_job_id"] and status["state"] == "failed" and
            status["exit_code"] == 1 and status["automatic_retry"] is False and
            status["output_complete"] is True and status["output_durable"] is True and
            status["terminal_publication_confirmed"] is True and status["timed_out"] is False,
            "authoritative original failure terminal")
    require(outer["exit_code_candidate"] == 1 and outer["child"]["returncode"] == 1 and
            outer["child"]["leader_reaped"] is True and outer["child"]["original_group_observed_empty"] is True
            and outer["original_leader_reaped"] is True and outer["qualification"] is None and
            outer["automatic_retries"] == 0 and outer["cleanup"] is None,
            "original outer failure and closure")
    require({key: outer["archive"][key] for key in ("bytes", "sha256")} == protocol["original_archive"],
            "outer binds exact original archive")
    reader = load_independent_reader(args.reader)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        names = {info.filename for info in infos}
        require(len(infos) == len(names) == 46 and names == set(protocol["original_member_names"]),
                "exact original partial namespace")
        require(sum(info.file_size for info in infos) <= 256 * MIB and
                all(not info.is_dir() and not info.flag_bits & 1 and info.compress_type == zipfile.ZIP_DEFLATED
                    and info.file_size <= 176 * MIB for info in infos), "original archive bounds")
        index = decode(archive.read("OUTER_MEMBERS.json"))
        rows = {row["path"]: row for row in index["files"]}
        require(len(rows) == len(index["files"]) == 45 and set(rows) == names - {"OUTER_MEMBERS.json"},
                "complete original payload index")
        for name, row in rows.items():
            require(set(row) == {"path", "bytes", "sha256"}, "exact original member fields")
            digest, count = hashlib.sha256(), 0
            with archive.open(name) as stream:
                while data := stream.read(MIB):
                    digest.update(data)
                    count += len(data)
            require({"bytes": count, "sha256": digest.hexdigest()} ==
                    {"bytes": row["bytes"], "sha256": row["sha256"]}, "original payload SHA/CRC " + name)
        old_raw = archive.read("inputs/PROTOCOL_R0.json")
        require(sha(old_raw) == OLD_PROTOCOL_SHA, "original scientific protocol unchanged")
        old_protocol = decode(old_raw)
        require(old_protocol["planned_counts"]["Core_successes"] == 393529 and
                old_protocol["planned_counts"]["Core_unit_refusals"] == 2018,
                "original incorrect declarations preserved")
        binding_raw = archive.read("inputs/EXECUTION_BINDING_R0.private.json")
        require(identity(binding_raw) == protocol["original_binding"], "original execution binding")
        binding = decode(binding_raw)
        require({"inputs/" + name for name in binding["files"]} | {"inputs/EXECUTION_BINDING_R0.private.json"}
                == {name for name in names if name.startswith("inputs/")}, "all original execution inputs")
        for name, expected in binding["files"].items():
            require(identity(archive.read("inputs/" + name)) == expected, "original frozen input " + name)
        compiler_result = audit_compiler_and_failure(archive, old_protocol)
        guards = audit_saved_guards(archive, binding, compiler_result)
        standard = audit_standard(archive, reader, protocol["original_standard_stream"])
        require("partial/evidence/SPECIAL_PREFIX.jsonl" not in names and
                "partial/evidence/SPECIAL_RECORDS.json" not in names and
                "partial/evidence/RESULT.json" not in names, "unexecuted specials and no forged success result")
    require(stable_bytes(args.archive, 31 * MIB) == raw, "original archive unchanged after audit")
    return {"schema": "hepta.probability-q16.original-standard-saved-review.r0",
            "status": "standard_saved_records_verified_original_whole_gate_failed",
            "original_whole_gate": {"operator_exit": 1, "outer_exit": 1, "child_exit": 1,
                                     "qualified_as_whole_gate": False},
            "standard": standard, "compiler_and_frontier": compiler_result, "guards": guards,
            "original_archive": {**identity(raw), "members": 46, "payloads": 45,
                                  "all_payload_hashes_and_crc_verified": True},
            "original_outer_cost": {name: outer[name] for name in (
                "parent_CPU_seconds_cumulative", "children_CPU_seconds_cumulative",
                "wall_through_archive_readback_seconds")},
            "specials_executed_in_original": 0, "specials_remaining": 11,
            "new_candidate_compiler_VM_native_random_fit_adoption_calls": 0,
            "reader_elapsed_seconds_before_result": time.monotonic() - START,
            "aggregate_CPU_is_not_claimed": True}


def main():
    parser = argparse.ArgumentParser()
    for name in ("archive", "outer", "status", "reader", "protocol", "protocol-sha256", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    protocol_raw = stable_bytes(args.protocol, MIB)
    require(sha(protocol_raw) == args.protocol_sha256, "frozen saved-review protocol")
    protocol = decode(protocol_raw)
    require(identity(stable_bytes(__file__, MIB)) == protocol["reader_source"], "saved-review source pin")
    require(identity(stable_bytes(args.reader, MIB)) == protocol["independent_reader"], "independent reader pin")
    resource.setrlimit(resource.RLIMIT_CPU, (90, 100))
    resource.setrlimit(resource.RLIMIT_AS, (512 * MIB, 512 * MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 * MIB, 2 * MIB))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    def expired(*_):
        raise TimeoutError("saved review 120-second wall trigger")

    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, 120)
    write_new(args.output + ".INTENT.json", {"schema": "saved-standard-review.intent.r0",
              "protocol": identity(protocol_raw), "new_candidate_compiler_VM_native": 0,
              "original_whole_gate_stays_failed": True})
    try:
        result = audit(args, protocol)
        require(time.monotonic() - START < 120, "saved review pre-result wall")
        write_new(args.output, result)
        require(time.monotonic() - START < 120, "saved review post-fsync wall")
        print(json.dumps(result, sort_keys=True), flush=True)
    except BaseException as error:
        write_new(args.output + ".FAILURE.json", {"error": repr(error), "traceback": traceback.format_exc(),
                  "original_whole_gate_stays_failed": True, "new_candidate_compiler_VM_native": 0})
        raise
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


if __name__ == "__main__":
    main()
