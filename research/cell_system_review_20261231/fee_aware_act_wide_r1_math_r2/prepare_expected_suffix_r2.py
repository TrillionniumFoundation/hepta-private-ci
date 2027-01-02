"""One bounded suffix preparation after the retained incomplete R0 attempt.

This entry binds the original 8,436 complete rows without re-evaluation and
computes only ordinals 8,436 through 8,632. It neither loads the official
compiler nor emits, imports or calls machine code. The R0 timeout remains failed.
"""
import argparse
import ast
import base64
import encodings.cp437
import fractions
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import sys
import time
import traceback
import types
import zipfile

MIB = 1 << 20
START, CPU_START = time.monotonic(), time.process_time()
OUT = None
CALLS = {"bigint_evaluate_entered": 0, "bigint_evaluate_completed": 0,
         "limb_evaluate_entered": 0, "limb_evaluate_completed": 0,
         "uncertain_detail_calls": 0, "numeric_certificates": 0,
         "core_refusals": 0, "abi_only_rows": 0, "internal_component_checks": 0,
         "candidate_compiler_calls": 0, "VM_calls": 0, "native_calls": 0,
         "fit_calls": 0, "new_samples": 0, "owner_calls": 0}
LOG_COUNTS = {"log_intervals": 0, "log_terms": 0, "saved_actions_equal": 0}


def need(ok, message):
    if type(ok) is not bool or not ok:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False)+"\n").encode("utf-8")


def strict(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, "unique JSON keys")
            out[key] = value
        return out
    def bad(value):
        raise ValueError("non-finite constant: " + value)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=bad)


def read_regular(path, limit=20*MIB):
    path = Path(path)
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size <= limit,
         "bounded ordinary single-link file: " + str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        first = os.fstat(fd)
        need((st.st_dev, st.st_ino) == (first.st_dev, first.st_ino), "same opened inode")
        data, total = [], 0
        while True:
            chunk = os.read(fd, min(65536, limit+1-total))
            if not chunk:
                break
            total += len(chunk)
            need(total <= limit, "stream byte cap")
            data.append(chunk)
        last = os.fstat(fd)
        need((first.st_size, first.st_mtime_ns, first.st_ctime_ns) ==
             (last.st_size, last.st_mtime_ns, last.st_ctime_ns), "file stable while read")
        return b"".join(data)
    finally:
        os.close(fd)


def pin(path, expected, limit=20*MIB):
    raw = read_regular(path, limit)
    need(len(raw) == expected["bytes"] and digest(raw) == expected["sha256"],
         "exact file identity: " + str(path))
    return raw


def put(name, raw):
    need(type(raw) is bytes and len(raw) <= 20*MIB, "individual output cap")
    with (OUT/name).open("xb") as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())
    return {"path": name, "bytes": len(raw), "sha256": digest(raw)}


def record(name, value):
    return put(name, canonical(value))


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def input_guard(root, protocol, protocol_raw):
    declared = protocol["files"]
    expected_files = set(declared)|{"PROTOCOL.json"}
    expected_dirs = {""}
    for name in expected_files:
        p = Path(name)
        need(not p.is_absolute() and ".." not in p.parts, "bounded relative input name")
        expected_dirs.update(str(parent) if str(parent) != "." else "" for parent in p.parents)
    actual_files, actual_dirs = set(), {""}
    for parent, dirs, files in os.walk(root, followlinks=False):
        parent_path = Path(parent)
        if parent_path == root and "attempt_r0" in dirs:
            dirs.remove("attempt_r0")
        for name in dirs:
            p = parent_path/name; st = p.lstat()
            need(stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode), "ordinary input directory")
            actual_dirs.add(p.relative_to(root).as_posix())
        for name in files:
            p = parent_path/name
            need(stat.S_ISREG(p.lstat().st_mode), "ordinary input namespace")
            actual_files.add(p.relative_to(root).as_posix())
    need(actual_files == expected_files and actual_dirs == expected_dirs,
         "complete staged input file/directory closure")
    identities = []
    for name, expected in sorted(declared.items()):
        raw = pin(root/name, expected)
        identities.append({"path": name, "bytes": len(raw), "sha256": digest(raw)})
    need(read_regular(root/"PROTOCOL.json") == protocol_raw, "protocol bytes unchanged")
    return {"files": identities, "protocol_sha256": digest(protocol_raw)}


def environment(root, protocol):
    expected = strict(pin(root/"ENVIRONMENT.json", protocol["files"]["ENVIRONMENT.json"]))
    p = Path(sys.executable).resolve(strict=True)
    raw_python = read_regular(p, 16*MIB)
    need(str(p) == expected["python"]["resolved"]
         and len(raw_python) == expected["python"]["bytes"]
         and digest(raw_python) == expected["python"]["sha256"],
         "original interpreter bytes")
    need(sys.version == expected["python_version"] and sys.implementation.name == "cpython"
         and sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode,
         "exact isolated interpreter identity")
    need(sys.platform == expected["sys_platform"] and sys.byteorder == expected["byteorder"]
         and platform.machine() == expected["machine"]
         and sorted(os.sched_getaffinity(0)) == expected["affinity"], "original runtime platform")
    source_paths = {str((root/name).resolve()): row for name, row in protocol["files"].items()
                    if name.startswith("source/")}
    actual_runtime, actual_sources = {}, {}
    for module in tuple(sys.modules.values()):
        name = getattr(module, "__file__", None)
        if not name:
            continue
        path = Path(name).resolve(strict=True)
        if not path.is_file():
            continue
        key = str(path)
        raw = read_regular(path, 32*MIB)
        identity = {"bytes": len(raw), "sha256": digest(raw)}
        if key in source_paths:
            need(identity == source_paths[key], "loaded mathematical source bytes")
            actual_sources[key] = identity
        else:
            need(key in expected["runtime_files"]
                 and identity == expected["runtime_files"][key], "complete allowed stdlib file")
            actual_runtime[key] = identity
    need(actual_runtime == expected["runtime_files"], "all original loaded runtime files")
    mapped = {}
    for line in Path("/proc/self/maps").read_text().splitlines():
        parts = line.split(None, 5)
        if len(parts) != 6 or not parts[5].startswith("/"):
            continue
        need(not parts[5].endswith(" (deleted)"), "no deleted mapped file")
        path = Path(parts[5]).resolve(strict=True)
        raw = read_regular(path, 64*MIB)
        mapped[str(path)] = {"bytes": len(raw), "sha256": digest(raw)}
    need(mapped == expected["mapped_files"], "all original mapped file identities")
    return {"python": expected["python"], "runtime_files": actual_runtime,
            "mapped_files": mapped, "loaded_mathematical_sources": actual_sources,
            "affinity": expected["affinity"]}


def load_source(root, protocol, name, module_name):
    raw = pin(root/name, protocol["files"][name])
    module = types.ModuleType(module_name)
    module.__file__ = str(root/name)
    module.__package__ = ""
    sys.modules[module_name] = module
    exec(compile(raw, str(root/name), "exec", dont_inherit=True), module.__dict__)
    return module


def line(handle, obj, limit):
    raw = canonical(obj)
    need(len(raw) <= limit, "bounded complete per-case record")
    handle.write(raw)
    return len(raw)


def check_output_budget():
    paths = []
    total = 0
    for p in OUT.iterdir():
        st = p.lstat()
        need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, "ordinary output namespace")
        if p.name == "EXPECTED_SUFFIX_RAW.zip":
            need(st.st_size <= 34*MIB, "complete archive cap")
        else:
            need(st.st_size <= 20*MIB, "complete raw member cap")
            total += st.st_size
        paths.append(p.name)
    need(total <= 32*MIB and len(paths) <= 24, "aggregate raw output cap")
    need(time.monotonic()-START < 60, "whole preparation wall budget")
    return {"raw_bytes": total, "files": len(paths)}


def seal():
    rows, payloads = [], {}
    for p in sorted(OUT.iterdir()):
        need(p.name not in ("CLOSED.json", "EXPECTED_SUFFIX_RAW.zip"), "single close")
        raw = read_regular(p)
        with p.open("rb") as handle:
            os.fsync(handle.fileno())
        rows.append({"path": p.name, "bytes": len(raw), "sha256": digest(raw)})
        payloads[p.name] = raw
    closed = canonical({"schema": "fee-act.expected-suffix-closure.r2", "files": rows})
    put("CLOSED.json", closed)
    with zipfile.ZipFile(OUT/"EXPECTED_SUFFIX_RAW.zip", "x",
                         compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, raw in payloads.items():
            archive.writestr(name, raw)
        archive.writestr("CLOSED.json", closed)
    path = OUT/"EXPECTED_SUFFIX_RAW.zip"
    with path.open("rb") as handle:
        os.fsync(handle.fileno())
    raw_zip = read_regular(path, 34*MIB)
    with zipfile.ZipFile(io.BytesIO(raw_zip)) as archive:
        need(len(archive.namelist()) == len(payloads)+1
             and set(archive.namelist()) == set(payloads)|{"CLOSED.json"}
             and archive.testzip() is None, "archive full member set and CRC")
        need(archive.read("CLOSED.json") == closed, "closed bytes inside archive")
        for name, raw in payloads.items():
            need(archive.read(name) == raw, "all archived bytes exact")
    sync_dir(OUT); sync_dir(OUT.parent)
    return {"bytes": len(raw_zip), "sha256": digest(raw_zip), "members": len(payloads)+1}


def deadline(signum, frame):
    raise TimeoutError("frozen preparation signal: " + str(signum))



def authenticate_original_prefix(root, protocol, cases):
    """Bind completed R0 lines; do not re-evaluate either mathematical reference."""
    original_zip = pin(root/"prefix/ORIGINAL_R0_FAILURE_PRIVATE.zip",
                       protocol["files"]["prefix/ORIGINAL_R0_FAILURE_PRIVATE.zip"])
    with zipfile.ZipFile(io.BytesIO(original_zip)) as archive:
        names = archive.namelist()
        need(len(names) == len(set(names)) == 43 and archive.testzip() is None,
             "entire retained failed archive CRC and member namespace")
        manifest = strict(archive.read("MANIFEST.json"))
        need(manifest["original_exec_exit_code"] == 1
             and manifest["full_math_qualification"] is False,
             "original private custody retains failure")
        rows = manifest["files"]
        need(len(rows) == len({row["path"] for row in rows}) == 42
             and set(names) == {row["path"] for row in rows}|{"MANIFEST.json"},
             "all original failed archive members")
        for row in rows:
            raw = archive.read(row["path"])
            need(len(raw) == row["bytes"] and digest(raw) == row["sha256"],
                 "complete original custody payload hash")
        for current, original in protocol["prefix_archive_members"].items():
            need(pin(root/current, protocol["files"][current]) == archive.read(original),
                 "every prefix copy equals its actual original archive bytes")
    original_protocol = strict(pin(root/"prefix/PROTOCOL_R0.private.json",
                                   protocol["files"]["prefix/PROTOCOL_R0.private.json"]))
    original_failure = strict(pin(root/"prefix/FAILURE_R0.json",
                                  protocol["files"]["prefix/FAILURE_R0.json"]))
    original_terminal = strict(pin(root/"prefix/ORIGINAL_EXEC_TERMINAL_R0.private.json",
                                   protocol["files"]["prefix/ORIGINAL_EXEC_TERMINAL_R0.private.json"]))
    original_before = strict(pin(root/"prefix/INPUT_BEFORE_R0.private.json",
                                 protocol["files"]["prefix/INPUT_BEFORE_R0.private.json"]))
    original_environment = strict(pin(root/"prefix/ENVIRONMENT_BEFORE_R0.private.json",
                                      protocol["files"]["prefix/ENVIRONMENT_BEFORE_R0.private.json"]))
    custody = strict(pin(root/"prefix/READ_ONLY_FAILURE_CUSTODY_RESULT_R0.private.json",
                         protocol["files"]["prefix/READ_ONLY_FAILURE_CUSTODY_RESULT_R0.private.json"]))
    need(original_terminal["exit_code"] == 1 and "session_id" not in original_terminal,
         "retained original failed terminal, never rewritten as success")
    need(original_failure["type"] == "TimeoutError"
         and original_failure["message"] == "frozen preparation signal: 14",
         "the original wall deadline failure")
    old_calls = original_failure["calls"]
    need(old_calls == {"VM_calls": 0, "abi_only_rows": 0,
                      "bigint_evaluate_completed": 8437, "bigint_evaluate_entered": 8437,
                      "candidate_compiler_calls": 0, "core_refusals": 0, "fit_calls": 0,
                      "internal_component_checks": 32, "limb_evaluate_completed": 8436,
                      "limb_evaluate_entered": 8437, "native_calls": 0, "new_samples": 0,
                      "numeric_certificates": 8436, "owner_calls": 0,
                      "uncertain_detail_calls": 0}, "all actual prefix costs including extra attempt")
    need(original_failure["independent_counts"] ==
         {"log_intervals": 16326, "log_terms": 1306080, "saved_actions_equal": 8436},
         "actual prefix oracle costs")
    old_protocol_raw = pin(root/"prefix/PROTOCOL_R0.private.json",
                           protocol["files"]["prefix/PROTOCOL_R0.private.json"])
    need(original_before["protocol_sha256"] == digest(old_protocol_raw),
         "original pre-import protocol guard")
    old_identities = [{"path": name, **identity}
                      for name, identity in sorted(original_protocol["files"].items())]
    need(original_before["files"] == old_identities
         and custody["all_original_inputs_unchanged_at_custody"] == old_identities,
         "all original input identities before and read-only post-failure custody")
    for name, identity in original_protocol["files"].items():
        need(protocol["files"][name] == identity, "original source/data reused byte for byte")
    frozen_environment = strict(pin(root/"ENVIRONMENT.json", protocol["files"]["ENVIRONMENT.json"]))
    for key in ("python", "runtime_files", "mapped_files", "affinity"):
        need(original_environment[key] == frozen_environment[key], "original runtime guard " + key)
    need(list(original_environment["loaded_mathematical_sources"].values()) ==
         [original_protocol["files"]["source/prepare_expected.py"]],
         "original entry observed before candidate imports")
    need(custody["complete_case_lines"] == custody["complete_certificate_lines"] == 8436
         and custody["full_panel_qualification"] is False
         and custody["producer_RESULT_present"] is False
         and custody["producer_CLOSED_present"] is False
         and custody["producer_archive_present"] is False,
         "prefix custody does not repair the original terminal")
    expected_raw = pin(root/"prefix/EXPECTED_CASES_R0.jsonl",
                       protocol["files"]["prefix/EXPECTED_CASES_R0.jsonl"])
    certificate_raw = pin(root/"prefix/INDEPENDENT_CERTIFICATES_R0.jsonl",
                          protocol["files"]["prefix/INDEPENDENT_CERTIFICATES_R0.jsonl"])
    need(expected_raw.endswith(b"\n") and certificate_raw.endswith(b"\n"),
         "no fabricated truncated tail")
    expected_lines, certificate_lines = expected_raw.splitlines(), certificate_raw.splitlines()
    need(len(expected_lines) == len(certificate_lines) == 8436, "exact completed prefix length")
    for ordinal, (a, b) in enumerate(zip(expected_lines, certificate_lines)):
        need(len(a)+1 <= 1536 and len(b)+1 <= 768, "original line bounds")
        old, certificate, case = strict(a), strict(b), cases[ordinal]
        need(type(old["ordinal"]) is type(certificate["ordinal"]) is int
             and old["ordinal"] == certificate["ordinal"] == case["ordinal"] == ordinal,
             "unique exact prefix order")
        for key in ("group", "requirement", "layout", "origin"):
            need(canonical(old[key]) == canonical(case[key]), "complete original panel metadata")
        for key in ("source", "output_before", "workspace_before"):
            need(old[key+"_hex"] == case[key].hex(), "complete original panel input bytes")
        need(old["group"] == "saved_rational" and old["requirement"] == "success"
             and old["expected_return_code"] == certificate["return_code"] == 96,
             "all completed original cases succeeded")
        out = bytes.fromhex(old["output_after_hex"])
        need(len(out) == 96 and out[:8] == b"FEEOUTR1"
             and int.from_bytes(out[8:16], "little") == 1
             and out[16:32] == case["source"][16:32]
             and old["workspace_after_hex"] == case["workspace_before"].hex(),
             "complete original successful ABI bytes")
        left = int.from_bytes(out[32:40], "little")-65536
        right = int.from_bytes(out[40:48], "little")-65536
        chosen = int.from_bytes(out[48:56], "little")-65536
        mode = int.from_bytes(out[56:64], "little")
        need((left, right, chosen, mode) ==
             (certificate["left"], certificate["right"], certificate["chosen"], certificate["mode"])
             and chosen == certificate["stored_action"] == case["origin"]["stored_action"],
             "all original action/bracket/certificate identities")
        coarse = tuple(int(v) for v in certificate["candidate_gain_q128"])
        fine = tuple(int(v) for v in certificate["independent_gain_q128"])
        need(len(coarse) == len(fine) == 2 and coarse[0] <= fine[0] <= fine[1] <= coarse[1]
             and tuple(int.from_bytes(out[p:p+16], "little", signed=True)
                       for p in (64, 80)) == coarse, "original full containment and signed bytes")
        if left == right:
            need(chosen == left and mode in (0, 1) and coarse == fine == (0, 0),
                 "original deadzone or exact optimum")
        elif mode == 2:
            need(right == left+1 and chosen == left and coarse[1] < 0,
                 "original strict left certificate")
        else:
            need(right == left+1 and mode == 3 and chosen == right and coarse[0] > 0,
                 "original strict right certificate")
    return {"schema": "fee-act.completed-prefix-byte-binding.r1",
            "rows": 8436, "ordinal_range": [0, 8436],
            "expected_bytes": len(expected_raw), "expected_sha256": digest(expected_raw),
            "certificate_bytes": len(certificate_raw), "certificate_sha256": digest(certificate_raw),
            "original_failure": original_failure, "original_terminal_exit_code": 1,
            "original_post_execution_runtime_observation": False,
            "prefix_reference_reexecutions": 0,
            "scope": "Exact saved-source, original-byte, counter and certificate binding only."}



def bind_actual_foreign_alias_layout(cases):
    """One realizable allocation for the declared source/output alias case."""
    need(len(cases) == 8633, "complete fixed panel before ABI-layout binding")
    original = cases[8632]
    need(original["ordinal"] == 8632 and original["group"] == "abi_alias"
         and original["requirement"] == "abi_refusal"
         and original["layout"] == "source_output_overlap"
         and original["origin"] == {"source_offset": 0, "output_offset": 8},
         "the sole frozen actual-alias case")
    source, output = original["source"], original["output_before"]
    need(len(source) == 32 and len(output) == 96 and original["workspace_before"] == b"",
         "exact alias allocation lengths")
    coherent_output = source[8:32]+output[24:]
    shared = source+coherent_output[24:]
    need(len(shared) == 104 and shared[:32] == source and shared[8:104] == coherent_output,
         "both before loans are slices of one real 104-byte allocation")
    changed = dict(original)
    changed["output_before"] = coherent_output
    changed["origin"] = {**original["origin"], "shared_allocation_bytes": 104,
                         "shared_before_hex": shared.hex()}
    return cases[:8632]+[changed]


def main():
    global OUT
    resource.setrlimit(resource.RLIMIT_CPU, (45, 50))
    resource.setrlimit(resource.RLIMIT_AS, (1024*MIB, 1024*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (36*MIB, 36*MIB))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    for value in (signal.SIGALRM, signal.SIGXCPU, signal.SIGTERM, signal.SIGINT):
        signal.signal(value, deadline)
    signal.pthread_sigmask(signal.SIG_UNBLOCK,
                          {signal.SIGALRM, signal.SIGXCPU, signal.SIGTERM, signal.SIGINT})
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 60-(time.monotonic()-START)))
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    target = root/"attempt_r0"
    target.mkdir(mode=0o700)
    OUT = target
    protocol_raw = read_regular(root/"PROTOCOL.json", 65536)
    need(digest(protocol_raw) == args.protocol_sha256, "exact request protocol binding")
    protocol = strict(protocol_raw)
    need(protocol["schema"] == "fee-act.wide-r1.expected-suffix-protocol.r2",
         "preparation scope")
    record("INTENT.json", {"protocol_sha256": digest(protocol_raw),
                          "scope": "one 197-row suffix only; original R0 timeout and all actual costs retained"})
    before = input_guard(root, protocol, protocol_raw)
    record("INPUT_BEFORE.private.json", before)
    record("ENVIRONMENT_BEFORE.private.json", environment(root, protocol))
    bigint = load_source(root, protocol, "source/reference.py", "fee_act_bigint_r1")
    limb = load_source(root, protocol, "source/limb_reference.py", "fee_act_limb_r1")
    panel = load_source(root, protocol, "source/panel.py", "fee_act_panel_r0")
    oracle = load_source(root, protocol, "source/independent_oracle.py", "fee_act_oracle_r0")
    cfg = load_source(root, protocol, "source/cfg_budget.py", "fee_act_cfg_bound_r0")
    adjacent = pin(root/"inputs/ADJACENT_ROBUSTNESS_R0.original.json",
                   protocol["files"]["inputs/ADJACENT_ROBUSTNESS_R0.original.json"])
    forecasts = pin(root/"inputs/FORECAST_THREE_ORIGINALS_R0.json",
                    protocol["files"]["inputs/FORECAST_THREE_ORIGINALS_R0.json"])
    cases = bind_actual_foreign_alias_layout(panel.build(adjacent, forecasts))
    prefix = authenticate_original_prefix(root, protocol, cases)
    record("ORIGINAL_PREFIX_BINDING.private.json", prefix)
    retained_helpers = strict(pin(root/"prefix/INTERNAL_COMPONENT_CHECKS_R0.json",
                                  protocol["files"]["prefix/INTERNAL_COMPONENT_CHECKS_R0.json"]))
    need(len(retained_helpers["checks"]) == 32, "original helper records retained without re-execution")
    record("RETAINED_INTERNAL_COMPONENT_CHECKS_R0.json", retained_helpers)
    canonical_core = pin(root/"inputs/CANONICAL_CORE.json",
                         protocol["files"]["inputs/CANONICAL_CORE.json"])
    retained_cfg = strict(pin(root/"prefix/STATIC_CFG_BOUND_R0.json",
                              protocol["files"]["prefix/STATIC_CFG_BOUND_R0.json"]))
    need(digest(canonical_core) == retained_cfg["canonical_sha256"], "original canonical source identity")
    record("RETAINED_STATIC_CFG_BOUND_R0.json", retained_cfg)
    classifications, groups = {}, {}
    forecast_passes = 0
    with (OUT/"EXPECTED_CASES.jsonl").open("xb") as expected_file, \
            (OUT/"INDEPENDENT_CERTIFICATES.jsonl").open("xb") as certificate_file:
        for case in cases[8436:]:
            requirement = case["requirement"]
            groups[case["group"]] = groups.get(case["group"], 0)+1
            if requirement == "abi_refusal":
                CALLS["abi_only_rows"] += 1
                need(case["group"] in ("abi_extent", "abi_alias"), "declared ABI-only class")
                abi_status = 1 if case["group"] == "abi_extent" else 4
                code, after, work = abi_status << 32, case["output_before"], case["workspace_before"]
                certificate = {"ordinal": case["ordinal"], "scope": "ABI-only refusal; no Core reference call",
                               "return_code": code, "abi_status": abi_status, "core_entered": False,
                               "native_return_u64_hex": format(code, "016x")}
            else:
                buffers = (case["source"], case["output_before"], case["workspace_before"])
                CALLS["bigint_evaluate_entered"] += 1
                big = bigint.evaluate(*buffers)
                CALLS["bigint_evaluate_completed"] += 1
                CALLS["limb_evaluate_entered"] += 1
                bounded = limb.evaluate(*buffers)
                CALLS["limb_evaluate_completed"] += 1
                need(big == bounded and type(big) is tuple and len(big) == 3,
                     "two independent arithmetic representations agree on complete ABI result")
                code, after, work = big
                if requirement == "core_refusal":
                    need(code == 0xFFFFFFFF and after == buffers[1] and work == buffers[2],
                         "Core domain/length refusal retains all mutable bytes")
                    CALLS["core_refusals"] += 1
                    certificate = {"ordinal": case["ordinal"], "return_code": code,
                                   "scope": "Core refusal; not ABI extent refusal"}
                else:
                    coarse = None
                    if code == 0xFFFFFFFD:
                        need(requirement == "numeric", "saved and actual forecast inputs require success")
                        p = bigint.probability_numerator(int.from_bytes(case["source"][16:24], "little"))
                        fee = int.from_bytes(case["source"][24:32], "little")
                        bracket = bigint.bracket(p, fee)
                        coarse = bigint.adjacent_gain_q128(p, fee, bracket["left"], bracket["right"])[0]
                        CALLS["uncertain_detail_calls"] += 1
                    certificate = oracle.audit_numeric(case, big, LOG_COUNTS, coarse)
                    CALLS["numeric_certificates"] += 1
                    if case["group"] == "original_forecast":
                        need(code == 96, "actual forecast finite-panel success")
                        forecast_passes += 1
            key = str(code)
            classifications[key] = classifications.get(key, 0)+1
            serial = {"ordinal": case["ordinal"], "group": case["group"],
                      "requirement": requirement, "layout": case["layout"],
                      "source_hex": case["source"].hex(),
                      "output_before_hex": case["output_before"].hex(),
                      "workspace_before_hex": case["workspace_before"].hex(),
                      "expected_return_code": code, "output_after_hex": after.hex(),
                      "workspace_after_hex": work.hex(), "origin": case["origin"]}
            line(expected_file, serial, 1536)
            line(certificate_file, certificate, 768)
            if case["ordinal"] % 64 == 0:
                for handle in (expected_file, certificate_file):
                    handle.flush(); os.fsync(handle.fileno())
                need(time.monotonic()-START < 60, "bounded case loop")
        for handle in (expected_file, certificate_file):
            handle.flush(); os.fsync(handle.fileno())
    expected_groups = dict(panel.GROUP_COUNTS)
    expected_groups["saved_rational"] -= 8436
    need(groups == expected_groups and len(cases) == 8633
         and CALLS["bigint_evaluate_entered"] == CALLS["bigint_evaluate_completed"] == 194
         and CALLS["limb_evaluate_entered"] == CALLS["limb_evaluate_completed"] == 194
         and CALLS["abi_only_rows"] == 3 and CALLS["core_refusals"] == 39
         and CALLS["numeric_certificates"] == 155 and LOG_COUNTS["saved_actions_equal"] == 89
         and forecast_passes == 15 and CALLS["internal_component_checks"] == 0,
         "complete fixed panel and reference ledger")
    need(CALLS["uncertain_detail_calls"] <= 51 and LOG_COUNTS["log_intervals"] <= 310
         and LOG_COUNTS["log_terms"] <= 24800, "bounded conditional interval work")
    after = input_guard(root, protocol, protocol_raw)
    record("INPUT_AFTER.private.json", after)
    need(after == before, "all mathematical sources and original inputs unchanged")
    record("ENVIRONMENT_AFTER.private.json", environment(root, protocol))
    result = {"schema": "fee-act.expected-suffix-result.r2", "status": "complete",
              "retained_original_exit_code": 1, "suffix_ordinal_range": [8436, 8633],
              "original_complete_prefix_rows": 8436, "full_panel_native_calls": 0,
              "original_calls": prefix["original_failure"]["calls"],
              "original_independent_counts": prefix["original_failure"]["independent_counts"],
              "new_panel_derivations": 1, "prefix_reference_reexecutions": 0,
              "calls": CALLS, "independent_counts": LOG_COUNTS, "groups": groups,
              "return_classifications": classifications, "original_forecast_successes": forecast_passes,
              "case_count": 197, "native_qualification": False, "owner_authority": False,
              "elapsed_seconds": time.monotonic()-START,
              "cpu_seconds": time.process_time()-CPU_START,
              "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    record("RESULT.json", result)
    check_output_budget()
    archive = seal()
    need(input_guard(root, protocol, protocol_raw) == before, "final input identity")
    environment(root, protocol)
    check_output_budget()
    need(not (OUT/"FAILURE.json").exists(), "no failure file")
    print(json.dumps({"status": "complete", "cases": 197, "prefix_rows": 8436, "calls": CALLS,
                      "archive": archive, "native_calls": 0}, sort_keys=True), flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        failure = {"schema": "fee-act.expected-suffix-failure.r2",
                   "type": type(exc).__name__, "message": str(exc),
                   "traceback": traceback.format_exc(), "calls": CALLS,
                   "independent_counts": LOG_COUNTS, "elapsed_seconds": time.monotonic()-START}
        if OUT is not None and OUT.is_dir():
            try:
                record("FAILURE.json", failure)
                sync_dir(OUT)
                if not (OUT/"CLOSED.json").exists() and time.monotonic()-START < 58:
                    check_output_budget(); seal()
            except BaseException as custody_error:
                print("failure custody could not finish: "+repr(custody_error), file=sys.stderr, flush=True)
        traceback.print_exc()
        raise SystemExit(1)
