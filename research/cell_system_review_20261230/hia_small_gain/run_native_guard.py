#!/usr/bin/env python3
"""Replay the 448 frozen integer cases against one qualified shared ELF.

The loader is confined to a fresh, resource-limited child. Qualification receipts
and their requests are checked before loading; finite replay is not a proof of
all-input correctness, a performance benchmark, or an adoption operation.
"""
import argparse
from collections import Counter
import copy
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import struct
import subprocess
import sys
import time
import traceback

ENTRY = "cell_small_gain_guard_q24"
NATIVE_SHA = "7c9bf66e0c061124534d6a618d0b2798f45c4522fb00dac108da1cfdf7913463"
CORE_SHA = "2309ff15d767ef8ab873c0520f601f908ed191ce2f6bc8eb8678b6cef5b386f5"
PINS = {
    "source.core.json": "588cfcad44fec646ad901f1b1e07ee54b1b078ed8112d32d6a2f95172d4a3ceb",
    "canonical.core.json": CORE_SHA,
    "WORKLOAD.json": "3c4dda2d9d6d0ced4057a4d7d183c9971f59ec4041466b6eb13d04b5c8a707df",
    "CONTEXT_MANIFEST.json": "4932bbdfe6eaf60ec9ff986bd75f16f5d1281606aa8ae4caa454f9dd962f9154",
    "CORE_VERIFICATION_RECEIPT.json": "5d1be54c184aa52fb7e9b27047dfb97c4d9da81da0a22e8d798dcdf4a5c92a2e",
    "NATIVE_VERIFICATION_RECEIPT.json": "b4ddbfa206382a173347202157027a87c11bc99ad301971113abd31e1a5efcda",
    "BUILD_RECEIPT.json": "5c3efc6828e70143c2447bc55aaef9372c37f8b5216d2abb9d5bd0e884e84277",
    "LOWERING_EVIDENCE.json": "9ca27b928a6ffb7584ea00f0a86c3600163dac98ad9b8d3dbe197d0f305d9df6",
    "ENCODING_EVIDENCE.json": "9025727006476f4080233de6fe911373d8165da2890464b5f4999b20ef6562fd",
    "native.o": "1bbd5a3eec6e79bea54163e5cb724a8191c16e23f03e3c7c68f049af48e59e09",
    "native.so": NATIVE_SHA,
}
NAMES = list(PINS) + [
    "OBJECTIVE.json", "COST_POLICY.json", "ARTIFACT_REQUESTS.json", "ARTIFACTS.json",
    "CONTEXT_REQUEST.json", "CONTEXT.json", "CANDIDATE_REQUEST.json", "CANDIDATE.json",
    "CORE_VERIFY_REQUEST.json", "CORE_VERIFY.json", "EMIT_REQUEST.json", "EMIT.json",
    "NATIVE_VERIFY_REQUEST.json", "NATIVE_VERIFY.json",
]
LIMITS = dict(cpu_seconds=5, address_space_bytes=128 * 1024 * 1024,
              file_size_bytes=4 * 1024 * 1024, open_files=64,
              stack_bytes=8 * 1024 * 1024, core_bytes=0)


class AdmissionError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise AdmissionError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def parse(raw):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            require(key not in out, "duplicate JSON key: " + key)
            out[key] = value
        return out
    def invalid(value):
        raise AdmissionError("nonfinite JSON constant: " + value)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid)


def read_bytes(path):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode), "regular file required: " + str(path))
        require(before.st_size <= 1024 * 1024, "input too large: " + str(path))
        chunks = []
        remaining = before.st_size
        while remaining:
            data = os.read(fd, min(remaining, 65536))
            require(bool(data), "short input read")
            chunks.append(data)
            remaining -= len(data)
        after = os.fstat(fd)
        require(not os.read(fd, 1), "input grew while read")
        require((before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                (after.st_size, after.st_mtime_ns, after.st_ctime_ns), "input changed while read")
        return b"".join(chunks)
    finally:
        os.close(fd)


def completed(value, label):
    require(value.get("contract_version") == "hepta.hia.agent-native.v1", label + " contract")
    require(value.get("status") == "completed", label + " not completed")
    require(isinstance(value.get("request_id"), str) and value["request_id"], label + " request identity")
    require(isinstance(value.get("result"), dict), label + " missing result")
    return value["result"]


def expected(arguments):
    q, p, a, b = arguments
    if q >= 2**24 or p >= 2**24 or a > 2**32 - 1 or b > 2**32 - 1:
        return 2
    return int((2**24 - q) * (2**24 - p) > a * b)


def validate_bundle(raw, expected_native_sha256):
    require(expected_native_sha256 == NATIVE_SHA, "explicit expected native SHA is not the frozen qualified ELF")
    require(set(raw) == set(NAMES), "missing or extra replay inputs")
    for name, digest in PINS.items():
        require(sha(raw[name]) == digest, "frozen byte identity: " + name)
    doc = {name: parse(value) for name, value in raw.items() if name.endswith(".json")}
    require(canonical(doc["source.core.json"]) == raw["canonical.core.json"], "source/canonical Core relation")
    workload = doc["WORKLOAD.json"]
    require(set(workload) == {"cases", "schema", "repetitions", "warmup_iterations"}, "workload fields")
    require(workload["schema"] == "hepta.hia.agent.workload.v1", "workload schema")
    require(type(workload["repetitions"]) is int and workload["repetitions"] == 1, "one repetition required")
    require(type(workload["warmup_iterations"]) is int and workload["warmup_iterations"] == 0, "no warmup required")
    require(type(workload["cases"]) is list and len(workload["cases"]) == 448, "448 cases required")
    counts = Counter()
    for case in workload["cases"]:
        require(set(case) == {"arguments", "expected", "function"} and case["function"] == ENTRY, "case entry")
        arguments = case["arguments"]
        require(type(arguments) is list and len(arguments) == 4, "four arguments required")
        require(all(type(v) is int and 0 <= v <= 2**64 - 1 for v in arguments), "exact u64 JSON integers required")
        outcome = expected(arguments)
        require(case["expected"] == {"status": "returned", "values": [outcome]}, "independent integer expected mismatch")
        counts[outcome] += 1
    require(dict(counts) == {0: 168, 1: 271, 2: 9}, "frozen class counts")

    artifacts = {}
    requests = doc["ARTIFACT_REQUESTS.json"]
    context_request = doc["CONTEXT_REQUEST.json"]
    catalog = context_request["catalog_sha256"]
    for name in ["source.core.json", "WORKLOAD.json", "OBJECTIVE.json", "COST_POLICY.json"]:
        request = requests[name]
        require(request["catalog_sha256"] == catalog, "artifact catalog mismatch")
        require(request["source"] == {"kind": "utf8", "file": name}, "artifact request file binding")
        result = completed(doc["ARTIFACTS.json"][name], name)
        require(result["artifact"]["sha256"] == sha(raw[name]), "retained artifact SHA: " + name)
        require(result["byte_length"] == str(len(raw[name])), "retained artifact length: " + name)
        artifacts[name] = result["artifact"]
    context_response = completed(doc["CONTEXT.json"], "context")
    context = context_response["context"]
    manifest = doc["CONTEXT_MANIFEST.json"]
    require(context["sha256"] == sha(raw["CONTEXT_MANIFEST.json"]), "context raw manifest SHA")
    require(context_response["manifest"]["sha256"] == context["sha256"], "context manifest reference")
    require(manifest["schema"] == "hepta.hia.agent.context.v1", "context schema")
    for key in ["catalog_sha256", "compiler_profile", "target_profile", "objective", "workload", "budget", "baseline_program"]:
        require(manifest[key] == context_request[key], "context request/manifest: " + key)
    require(manifest["workload"] == artifacts["WORKLOAD.json"], "context frozen workload")
    require(manifest["objective"] == artifacts["OBJECTIVE.json"], "context objective")
    require(manifest["budget"]["cost_policy"] == artifacts["COST_POLICY.json"], "context cost policy")
    require(manifest["context_is_execution_authority"] is False, "context is not authority")
    for key in ["compiler_profile", "target_profile"]:
        require(context_response[key] == context_request[key], "context profile response")

    candidate_request = doc["CANDIDATE_REQUEST.json"]
    candidate_response = completed(doc["CANDIDATE.json"], "candidate")
    candidate = candidate_response["candidate"]
    require(candidate_request["context"] == context, "candidate context")
    require(candidate_request["change"] == dict(kind="import", format="core-json", source=artifacts["source.core.json"]), "candidate source")
    require(candidate_response["core_admitted"] is True and candidate_response["adopted"] is False, "candidate admission/adoption")
    require(candidate["sha256"] == CORE_SHA, "canonical candidate Core")
    request_keys = []
    for name in ["CONTEXT_REQUEST.json", "CANDIDATE_REQUEST.json", "CORE_VERIFY_REQUEST.json", "EMIT_REQUEST.json", "NATIVE_VERIFY_REQUEST.json"]:
        request = doc[name]
        require(request["catalog_sha256"] == catalog, "request catalog: " + name)
        require(type(request["request_key"]) is str and bool(request["request_key"]), "request key: " + name)
        request_keys.append(request["request_key"])
        if name != "CONTEXT_REQUEST.json":
            require(request["context"] == context, "request context: " + name)
        if name not in ["CONTEXT_REQUEST.json", "CANDIDATE_REQUEST.json"]:
            require(request["candidate"] == candidate, "request candidate: " + name)
    require(len(set(request_keys)) == len(request_keys), "request keys must identify distinct operations")

    build = doc["BUILD_RECEIPT.json"]
    emit_request = doc["EMIT_REQUEST.json"]
    emit = completed(doc["EMIT.json"], "emit")
    require(emit["build_receipt"]["sha256"] == sha(raw["BUILD_RECEIPT.json"]), "build receipt raw SHA")
    require(build["schema"] == "hepta.hia.agent.build.v1", "build schema")
    require(build["candidate"] == candidate and emit["candidate"] == candidate, "build/emit candidate")
    require(build["context"] == context and build["core_sha256"] == CORE_SHA, "build context/Core")
    require(build["native_artifact"] == emit["native_artifact"], "emitted native reference")
    require(emit["native_artifact"]["sha256"] == expected_native_sha256, "native artifact byte pin")
    require(build["installation"] == manifest["installation"], "build/context installation")
    require(build["installation"]["catalog_sha256"] == catalog, "installed catalog")
    require(build["signatures"] == {ENTRY: {"params": ["u64"] * 4, "returns": ["u64"]}}, "exact scalar ABI")
    require(build["foreign_buffer_exports"] == [] and build["machine_plan"] is None, "no foreign or alternate machine plan")
    for key in ["backend_profile", "codegen", "output_kind", "verification_receipts"]:
        require(build[key] == emit_request[key], "build/emit request: " + key)
    require(build["output_kind"] == "shared" and build["codegen"]["kind"] == "canonical", "canonical shared output")
    require(emit["backend_profile"] == build["backend_profile"] and emit["target_profile"] == manifest["target_profile"], "emit target/backend")
    require(emit["codegen_backend"] == "hia-direct" and emit["llvm_codegen_used"] is False and emit["external_assembler_used"] is False, "direct codegen")
    native = build["native_build"]
    require(native["ok"] is True and native["artifact_sha256"] == expected_native_sha256, "native build outcome")
    require(native["artifact_bytes"] == len(raw["native.so"]), "native build length")
    require(native["core_sha256"] == CORE_SHA and native["input_sha256"] == CORE_SHA, "native input Core")
    require(native["target"] == "x86_64-unknown-linux-gnu" and native["kind"] == "shared", "native platform")
    require(native["external_abi"] == "SysV AMD64 scalar C functions; resources and multiple results are internal", "SysV ABI")
    require(native["exports"] == [ENTRY] and native["foreign_buffer_exports"] == [], "export inventory")
    inventory = native["binary_inventory"]
    require(inventory["format"] == "ELF64" and inventory["kind"] == "ET_DYN" and inventory["machine"] == 62, "ELF inventory")
    require(inventory["dynamic_exports"] == [ENTRY] and inventory["unresolved_imports"] == ["abort"], "closed symbol inventory")
    require(build["object_sha256"] == native["object_sha256"] == sha(raw["native.o"]), "object byte identity")
    require(build["object_artifact"] == native["object_artifact"], "object artifact identity")

    checks_by_claim = {}
    for prefix, claims in [("CORE", ["core_admission"]), ("NATIVE", ["encoding_check", "lowering_refinement"])]:
        request = doc[prefix + "_VERIFY_REQUEST.json"]
        response = completed(doc[prefix + "_VERIFY.json"], prefix + " verify")
        receipt_name = prefix + "_VERIFICATION_RECEIPT.json"
        receipt = doc[receipt_name]
        require(response["verification_receipt"]["sha256"] == sha(raw[receipt_name]), "immutable verification receipt SHA")
        require(receipt["schema"] == "hepta.hia.agent.verification.v1", "verification receipt schema")
        require(request["claims"] == claims, "required proof claims")
        require(response["subject"] == receipt["subject"] == request["subject"], "proof request/receipt subject")
        require(response["candidate"] == receipt["candidate"] == candidate, "proof candidate")
        require(receipt["context"] == context and receipt["candidate_core_sha256"] == CORE_SHA, "proof context/Core")
        require(receipt["base_program"] is None and receipt["base_core_sha256"] is None and request["base_program"] is None, "no different base program")
        require(receipt["validation_profile"] == request["validation_profile"], "validation profile")
        require(receipt["installation"] == build["installation"], "proof installation")
        require(receipt["checks"] == response["checks"], "saved proof checks differ from immutable receipt")
        require([c["claim"] for c in response["checks"]] == claims, "complete proof check sequence")
        for check in response["checks"]:
            require(check["schema"] == "hepta.hia.agent.proof-result.v1" and check["status"] == "proved", "proof not explicitly proved")
            require(check["property"]["id"] == check["claim"], "proof property identity")
            require(check["profile"] == check["validator"] == request["validation_profile"], "check profile")
            require(check["checker"]["installation"] == build["installation"], "checker installation")
            subject = check["subject"]
            require(subject["context"] == context and subject["candidate"] == candidate and subject["candidate_core_sha256"] == CORE_SHA, "check Core/context subject")
            require(subject["target_profile"] == manifest["target_profile"], "check target profile")
            for key, value in request["subject"].items():
                require(subject[key] == value, "check requested subject field: " + key)
            require(check["execution_authority_granted"] is False, "proof is not execution authority")
            require(type(check["assumptions"]) is list and type(check["unproved_obligations"]) is list, "explicit proof boundaries")
            checks_by_claim[check["claim"]] = check
    core_response = completed(doc["CORE_VERIFY.json"], "core")
    require(emit_request["verification_receipts"] == [core_response["verification_receipt"]], "emit uses this Core proof")
    native_subject = doc["NATIVE_VERIFY_REQUEST.json"]["subject"]
    require(native_subject == dict(kind="native_artifact", backend_profile=build["backend_profile"],
                                  build_receipt=emit["build_receipt"], native_artifact=emit["native_artifact"]), "native proof emitted-object binding")
    for claim, name in [("encoding_check", "ENCODING_EVIDENCE.json"), ("lowering_refinement", "LOWERING_EVIDENCE.json")]:
        check = checks_by_claim[claim]
        evidence = doc[name]
        require(check["evidence_artifact"]["sha256"] == sha(raw[name]), "proof evidence bytes: " + claim)
        binding = evidence["proof_binding"]
        for key in ["claim", "status", "subject", "checker", "property", "profile", "assumptions", "unproved_obligations"]:
            require(binding[key] == check[key], "proof evidence binding: " + key)
    encoding = doc["ENCODING_EVIDENCE.json"]
    require(encoding["bytes_equal"] is True and encoding["object_identity_equal"] is True, "encoding identity not proved")
    require(encoding["actual_sha256"] == encoding["rederived_sha256"] == expected_native_sha256, "encoding final ELF")
    lowering = doc["LOWERING_EVIDENCE.json"]
    require(lowering["outcome"] == "proved" and lowering["deadline_met"] is True, "independent lowering outcome")
    require(lowering["method"] == "independent_safe_core_machine_validation" and
            lowering["service_profile"] == "hia.agent.safe-core.scalar-supplied-elf.x86_64.v1", "independent scalar lowering profile")
    require(lowering["validation"]["ok"] is True and lowering["validation"]["complete"] is True, "incomplete native refinement")
    binding = lowering["artifact_binding"]
    require(binding["final_image_sha256"] == expected_native_sha256 and binding["candidate_core_sha256"] == CORE_SHA, "independent lowering image/Core")
    require(binding["native_artifact"] == emit["native_artifact"] and binding["build_receipt"] == emit["build_receipt"], "lowering artifact receipt")
    require(binding["object_sha256"] == sha(raw["native.o"]) and binding["entry_symbols"] == [ENTRY] and binding["foreign_buffer_exports"] == [], "lowering object/export")
    image = raw["native.so"]
    require(len(image) >= 64 and image[:7] == b"\x7fELF\x02\x01\x01", "ELF64 little-endian header")
    require(struct.unpack_from("<HHI", image, 16) == (3, 62, 1), "actual ET_DYN x86-64 header")
    return dict(context=context, candidate=candidate, native_artifact=emit["native_artifact"],
                build_receipt=emit["build_receipt"], expected_counts={str(k): counts[k] for k in sorted(counts)},
                cases=448, source_sha256=sha(raw["source.core.json"]), core_sha256=CORE_SHA,
                workload_sha256=sha(raw["WORKLOAD.json"]), native_sha256=expected_native_sha256,
                qualification_claims=list(checks_by_claim), context_budget=manifest["budget"],
                proof_assumptions={k: v["assumptions"] for k, v in checks_by_claim.items()},
                unproved_obligations={k: v["unproved_obligations"] for k, v in checks_by_claim.items()})


def publish(path, raw):
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def publish_json(path, value):
    publish(path, json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False).encode() + b"\n")


def limits():
    selected = [(resource.RLIMIT_CPU, LIMITS["cpu_seconds"], "cpu_seconds"),
                (resource.RLIMIT_AS, LIMITS["address_space_bytes"], "address_space_bytes"),
                (resource.RLIMIT_FSIZE, LIMITS["file_size_bytes"], "file_size_bytes"),
                (resource.RLIMIT_NOFILE, LIMITS["open_files"], "open_files"),
                (resource.RLIMIT_STACK, LIMITS["stack_bytes"], "stack_bytes"),
                (resource.RLIMIT_CORE, 0, "core_bytes")]
    observed = {}
    for kind, desired, name in selected:
        unused_soft, hard = resource.getrlimit(kind)
        bound = desired if hard == resource.RLIM_INFINITY else min(desired, hard)
        resource.setrlimit(kind, (bound, bound))
        observed[name] = list(resource.getrlimit(kind))
    return observed


def child(args):
    observed_limits = limits()
    require(0 < args.timeout_seconds <= 120, "child wall deadline")
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.setitimer(signal.ITIMER_REAL, args.timeout_seconds)
    start = time.perf_counter()
    folder = args.output.resolve()
    snapshot = folder / "inputs"
    require(sha(read_bytes(Path(__file__))) == args.runner_sha256, "child runner byte identity")
    admission_raw = read_bytes(folder / "ADMISSION.json")
    require(sha(admission_raw) == args.admission_sha256, "parent admission identity")
    admission = parse(admission_raw)
    raw = {name: read_bytes(snapshot / name) for name in NAMES}
    require({name: sha(value) for name, value in raw.items()} == admission["input_sha256"], "child input snapshot identity")
    checked = validate_bundle(raw, args.expected_native_sha256)
    require(checked == admission["qualification"], "parent/child qualification disagreement")
    require(platform.system() == "Linux" and platform.machine() in ["x86_64", "AMD64"] and sys.byteorder == "little", "Linux x86_64 host required")
    import ctypes
    import fcntl
    require(ctypes.sizeof(ctypes.c_void_p) == ctypes.sizeof(ctypes.c_long) == ctypes.sizeof(ctypes.c_uint64) == 8, "LP64/u64 ABI required")
    fd = os.memfd_create("qualified-cell-small-gain", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    try:
        view = memoryview(raw["native.so"])
        while view:
            written = os.write(fd, view)
            require(written > 0, "short memfd write")
            view = view[written:]
        # Some CPython builds omit these names. Values are the Linux UAPI
        # linux/fcntl.h constants, verified against this host's headers.
        seal_values = {"F_SEAL_SEAL": 0x0001, "F_SEAL_SHRINK": 0x0002,
                       "F_SEAL_GROW": 0x0004, "F_SEAL_WRITE": 0x0008}
        seals = 0
        for name, value in seal_values.items():
            require(getattr(fcntl, name, value) == value, "unexpected Linux seal constant")
            seals |= value
        add_seals = getattr(fcntl, "F_ADD_SEALS", 1024 + 9)
        get_seals = getattr(fcntl, "F_GET_SEALS", 1024 + 10)
        require(add_seals == 1033 and get_seals == 1034, "unexpected Linux fcntl commands")
        fcntl.fcntl(fd, add_seals, seals)
        require(fcntl.fcntl(fd, get_seals) & seals == seals, "immutable ELF seals")
        require(sha(os.pread(fd, len(raw["native.so"]), 0)) == args.expected_native_sha256, "actual loaded memfd identity")
        library = ctypes.CDLL("/proc/self/fd/" + str(fd), mode=os.RTLD_NOW | os.RTLD_LOCAL)
        function = getattr(library, ENTRY)
        function.argtypes = [ctypes.c_uint64] * 4
        function.restype = ctypes.c_uint64
        workload = parse(raw["WORKLOAD.json"])
        counts = Counter()
        mismatches = []
        ffi_ns = 0
        with (folder / "CALLS.jsonl").open("xb", buffering=0) as journal:
            def log(row):
                data = canonical(row) + b"\n"
                remaining = memoryview(data)
                while remaining:
                    written = journal.write(remaining)
                    require(written and written > 0, "native journal write")
                    remaining = remaining[written:]
                os.fsync(journal.fileno())
            for index, case in enumerate(workload["cases"]):
                arguments = case["arguments"]
                wanted = case["expected"]["values"][0]
                log(dict(event="invocation_intent", index=index, arguments=arguments, expected=wanted))
                before = time.perf_counter_ns()
                actual = int(function(*arguments))
                elapsed = time.perf_counter_ns() - before
                log(dict(event="returned", index=index, arguments=arguments, expected=wanted,
                         actual=actual, matched=actual == wanted, ffi_elapsed_ns=elapsed))
                counts[str(actual)] += 1
                ffi_ns += elapsed
                if actual != wanted:
                    mismatches.append(index)
        summary = dict(schema="hepta.cell.small-gain-native-child.v1", passed=not mismatches,
                       pid=os.getpid(), parent_pid=os.getppid(), actual_returned_calls=sum(counts.values()),
                       return_code_counts=dict(counts), mismatch_indices=mismatches,
                       ffi_elapsed_seconds=ffi_ns / 1e9, child_wall_seconds=time.perf_counter() - start,
                       resource_limits=observed_limits, native_sha256=args.expected_native_sha256,
                       workload_sha256=checked["workload_sha256"], source_sha256=checked["source_sha256"],
                       core_sha256=CORE_SHA, loader="sealed Linux memfd; RTLD_NOW|RTLD_LOCAL",
                       python=platform.python_version(), host=dict(system=platform.system(), machine=platform.machine(),
                       libc=platform.libc_ver()), bounded_subprocess_not_general_sandbox=True)
        publish_json(folder / "CHILD_SUMMARY.json", summary)
        return 0 if summary["passed"] else 1
    finally:
        os.close(fd)


def negative_checks(raw):
    outcomes = []
    mutations = [
        ("wrong_explicit_native_pin", None, None, "0" * 64),
        ("changed_ELF_bytes", "native.so", lambda value: value[:-1] + bytes([value[-1] ^ 1]), NATIVE_SHA),
        ("native_check_not_proved", "NATIVE_VERIFY.json", None, NATIVE_SHA),
        ("different_candidate_context", "CANDIDATE_REQUEST.json", None, NATIVE_SHA),
    ]
    for name, key, mutate, pin in mutations:
        altered = dict(raw)
        if mutate:
            altered[key] = mutate(raw[key])
        elif key:
            value = copy.deepcopy(parse(raw[key]))
            if name == "native_check_not_proved":
                value["result"]["checks"][1]["status"] = "unsupported"
            else:
                value["context"]["sha256"] = "0" * 64
            altered[key] = canonical(value)
        try:
            validate_bundle(altered, pin)
        except AdmissionError as error:
            outcomes.append(dict(case=name, rejected=True, reason=str(error), native_calls=0))
        else:
            raise AdmissionError("negative admission unexpectedly accepted: " + name)
    return outcomes


def read_journal(folder, workload):
    path = folder / "CALLS.jsonl"
    rows, pending, matched, counts, ffi_ns = [], None, 0, Counter(), 0
    if not path.exists():
        return dict(confirmed_returns=0, possible_additional_calls=0, matched_cases=0,
                    return_code_counts={}, ffi_elapsed_seconds=0, journal_complete=True)
    data = read_bytes(path)
    complete = data.endswith(b"\n")
    lines = data.splitlines()
    if not complete:
        lines = lines[:-1]
    for line in lines:
        row = parse(line)
        index = row["index"]
        require(type(index) is int and 0 <= index < 448, "journal case index")
        case = workload["cases"][index]
        require(row["arguments"] == case["arguments"] and row["expected"] == case["expected"]["values"][0], "journal frozen case identity")
        if row["event"] == "invocation_intent":
            require(pending is None and index == len(rows), "journal invocation order")
            pending = index
        else:
            require(row["event"] == "returned" and pending == index, "journal return order")
            require(type(row["actual"]) is int and 0 <= row["actual"] < 2**64, "journal u64 result")
            require(row["matched"] == (row["actual"] == row["expected"]), "journal match flag")
            require(type(row["ffi_elapsed_ns"]) is int and row["ffi_elapsed_ns"] >= 0, "journal timer")
            rows.append(row)
            counts[str(row["actual"])] += 1
            matched += int(row["matched"])
            ffi_ns += row["ffi_elapsed_ns"]
            pending = None
    return dict(confirmed_returns=len(rows), possible_additional_calls=int(pending is not None),
                pending_invocation_index=pending, matched_cases=matched, return_code_counts=dict(counts),
                ffi_elapsed_seconds=ffi_ns / 1e9, journal_complete=complete,
                journal_sha256=sha(data), journal_bytes=len(data))


def parent(args):
    folder = args.output.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    result = dict(schema="hepta.cell.small-gain-native-execution.v1", passed=False,
                  scope="one frozen finite replay; no all-input proof, performance or adoption claim",
                  native_calls=0, child_returncode=None, timeout=False)
    spawned = False
    try:
        require(0 < args.timeout_seconds <= 120, "wall timeout must be in (0,120] seconds")
        raw = {name: read_bytes(args.evidence_dir / name) for name in NAMES}
        qualification = validate_bundle(raw, args.expected_native_sha256)
        require(args.timeout_seconds * 1000 <= qualification["context_budget"]["max_native_wall_ms"], "context native wall budget")
        require(LIMITS["address_space_bytes"] <= int(qualification["context_budget"]["max_memory_bytes"]), "context memory budget")
        admission = dict(schema="hepta.cell.small-gain-native-admission.v1", qualification=qualification,
                         input_sha256={name: sha(value) for name, value in raw.items()},
                         input_bytes={name: len(value) for name, value in raw.items()},
                         negative_checks=negative_checks(raw), execution_authority="existing user task; receipts themselves grant none")
        snapshot = folder / "inputs"
        snapshot.mkdir(mode=0o700)
        for name, value in raw.items():
            publish(snapshot / name, value)
        script = read_bytes(Path(__file__).resolve())
        publish(snapshot / "run_native_guard.py", script)
        publish_json(folder / "ADMISSION.json", admission)
        admission_sha = sha(read_bytes(folder / "ADMISSION.json"))
        command = [sys.executable, "-I", "-B", str(snapshot / "run_native_guard.py"),
                   "--child", "--output", str(folder), "--expected-native-sha256", args.expected_native_sha256,
                   "--runner-sha256", sha(script), "--admission-sha256", admission_sha,
                   "--timeout-seconds", str(args.timeout_seconds)]
        publish_json(folder / "LAUNCH.json", dict(command=command, wall_timeout_seconds=args.timeout_seconds,
                     resource_limits=LIMITS, environment_keys=["PATH", "LANG", "LC_ALL"], start_new_session=True))
        process_start = time.perf_counter()
        with (folder / "CHILD_STDOUT.log").open("xb") as stdout, (folder / "CHILD_STDERR.log").open("xb") as stderr:
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                       cwd=folder, env={"PATH": os.defpath, "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"},
                                       close_fds=True, start_new_session=True)
            spawned = True
            try:
                process.wait(timeout=args.timeout_seconds)
            except subprocess.TimeoutExpired:
                result["timeout"] = True
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=5)
            finally:
                if process.poll() is None:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait(timeout=5)
        result["child_returncode"] = process.returncode
        result["subprocess_wall_seconds"] = time.perf_counter() - process_start
        journal = read_journal(folder, parse(raw["WORKLOAD.json"]))
        result.update(journal)
        result["native_calls"] = journal["confirmed_returns"] if journal["possible_additional_calls"] == 0 else None
        result["native_call_count_interval"] = [journal["confirmed_returns"], journal["confirmed_returns"] + journal["possible_additional_calls"]]
        result["qualification"] = qualification
        result["input_sha256"] = admission["input_sha256"]
        result["runner_sha256"] = sha(script)
        summary_path = folder / "CHILD_SUMMARY.json"
        summary = parse(read_bytes(summary_path)) if summary_path.exists() else None
        result["child_summary"] = summary
        if summary is not None:
            require(summary["actual_returned_calls"] == journal["confirmed_returns"] and
                    summary["return_code_counts"] == journal["return_code_counts"], "child/journal accounting")
            require(summary["native_sha256"] == args.expected_native_sha256 and
                    summary["workload_sha256"] == qualification["workload_sha256"], "child summary subject")
        result["passed"] = (not result["timeout"] and process.returncode == 0 and summary is not None and summary["passed"] is True
                            and journal["confirmed_returns"] == 448 and journal["possible_additional_calls"] == 0
                            and journal["matched_cases"] == 448 and journal["journal_complete"]
                            and journal["return_code_counts"] == qualification["expected_counts"])
    except BaseException as error:
        result["failure"] = dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
        if spawned and "confirmed_returns" not in result:
            result["native_calls"] = None
            result["native_call_count_unknown"] = True
    result["total_wall_seconds"] = time.perf_counter() - start
    result["candidate_adopted"] = False
    result["model_gains_measured"] = False
    result["timings_are_benchmark"] = False
    result["external_compile_proof_and_model_costs_included"] = False
    publish_json(folder / "RESULT.json", result)
    print(json.dumps({k: result.get(k) for k in ["passed", "native_calls", "child_returncode", "timeout", "return_code_counts", "matched_cases", "total_wall_seconds", "failure"]}, sort_keys=True))
    return 0 if result["passed"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-native-sha256", required=True)
    parser.add_argument("--timeout-seconds", type=float, default=20)
    parser.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--runner-sha256", help=argparse.SUPPRESS)
    parser.add_argument("--admission-sha256", help=argparse.SUPPRESS)
    args = parser.parse_args()
    return child(args) if args.child else parent(args)


if __name__ == "__main__":
    sys.exit(main())
