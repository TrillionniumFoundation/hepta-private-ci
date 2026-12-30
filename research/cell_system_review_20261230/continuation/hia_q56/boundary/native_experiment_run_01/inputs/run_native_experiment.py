#!/usr/bin/env python3
"""Bounded Q56 research replay; explicitly not a native qualification/adoption gate.

Requires exact Core-admission and encoding receipts. The unchanged unsupported
lowering receipt remains part of every frozen experiment. This separate runner
does not consume or weaken the existing qualified small-gain execution guard.
"""

import argparse
import ctypes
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

S = 1 << 56
U64_MAX = (1 << 64) - 1
ARITY = {"mul": 2, "ready": 2, "boundary": 5}
NAMES = ["source.core.json", "canonical.core.json", "WORKLOAD.json", "OBJECTIVE.json",
         "COST_POLICY.json", "ARTIFACTS.json", "ARTIFACT_REQUESTS.json", "CONTEXT.json",
         "CONTEXT_REQUEST.json", "CONTEXT_MANIFEST.json", "CANDIDATE.json", "CANDIDATE_REQUEST.json",
         "CORE_VERIFY.json", "CORE_VERIFY_REQUEST.json", "CORE_VERIFICATION_RECEIPT.json",
         "EMIT.json", "EMIT_REQUEST.json", "BUILD_RECEIPT.json", "NATIVE_VERIFY.json",
         "NATIVE_VERIFY_REQUEST.json", "NATIVE_VERIFICATION_RECEIPT.json", "ENCODING_EVIDENCE.json",
         "LOWERING_EVIDENCE.json", "native.o", "native.so"]
LIMITS = {"cpu_seconds": 5, "address_space_bytes": 128 * 1024 * 1024,
          "file_size_bytes": 4 * 1024 * 1024, "open_files": 64,
          "stack_bytes": 8 * 1024 * 1024, "core_bytes": 0}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def parse(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def stable_read(path):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= 1024 * 1024,
                "regular bounded input required")
        raw = bytearray()
        while len(raw) < before.st_size:
            part = os.read(fd, min(65536, before.st_size - len(raw)))
            require(part, "short read")
            raw.extend(part)
        after = os.fstat(fd)
        require(not os.read(fd, 1), "input grew")
        require((before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                (after.st_size, after.st_mtime_ns, after.st_ctime_ns), "input changed")
        return bytes(raw)
    finally:
        os.close(fd)


def reference(kind, values):
    require(len(values) == ARITY[kind] and all(type(v) is int and 0 <= v <= U64_MAX for v in values),
            "canonical u64 arguments")
    if any(v > S for v in values):
        return U64_MAX
    if kind == "mul":
        return values[0] * values[1] // S
    if kind == "ready":
        a, h = values
        return (2 * (S - h) * a + S * S) // (3 * S)
    b, a, c, p, h = values
    return (16 * S * b + (3 * c + 9 * p) * S + 4 * h * a) // (32 * S)


def completed(document):
    require(document.get("contract_version") == "hepta.hia.agent-native.v1" and
            document.get("status") == "completed", "incomplete HIA response")
    return document["result"]


def inspect(directory, kind, expected_native, expected_bundle):
    raw = {name: stable_read(directory / name) for name in NAMES}
    bundle_raw = stable_read(directory / "BUNDLE.json")
    require(digest(bundle_raw) == expected_bundle, "explicit frozen bundle byte identity")
    bundle = parse(bundle_raw)
    require(bundle["module"] == kind and set(bundle["files"]) == set(NAMES), "frozen input inventory")
    for name, value in raw.items():
        require(digest(value) == bundle["files"][name], "frozen input byte identity: " + name)
    doc = {name: parse(value) for name, value in raw.items() if name.endswith(".json")}
    source = json.dumps(doc["source.core.json"], sort_keys=True, separators=(",", ":")).encode()
    require(source == raw["canonical.core.json"], "source/canonical Core mismatch")
    core_sha, native_sha = digest(source), digest(raw["native.so"])
    require(native_sha == expected_native, "explicit native byte identity mismatch")
    entry = "hcsn_renewal_" + kind + "_q56"
    candidate = completed(doc["CANDIDATE.json"])
    require(candidate["core_admitted"] is True and candidate["adopted"] is False, "candidate state")
    require(candidate["candidate"]["sha256"] == core_sha, "candidate byte identity")
    context = completed(doc["CONTEXT.json"])
    require(context["context"]["sha256"] == digest(raw["CONTEXT_MANIFEST.json"]), "context byte identity")
    manifest = doc["CONTEXT_MANIFEST.json"]
    require(manifest["context_is_execution_authority"] is False, "context grants no execution authority")
    for name in ("source.core.json", "WORKLOAD.json", "OBJECTIVE.json", "COST_POLICY.json"):
        artifact = completed(doc["ARTIFACTS.json"][name])
        require(artifact["artifact"]["sha256"] == digest(raw[name]) and
                artifact["byte_length"] == str(len(raw[name])), "retained input bytes: " + name)
    require(manifest["workload"] == completed(doc["ARTIFACTS.json"]["WORKLOAD.json"])["artifact"], "workload context binding")
    require(manifest["objective"] == completed(doc["ARTIFACTS.json"]["OBJECTIVE.json"])["artifact"], "objective binding")
    require(manifest["budget"]["cost_policy"] == completed(doc["ARTIFACTS.json"]["COST_POLICY.json"])["artifact"], "cost binding")
    emit = completed(doc["EMIT.json"])
    build = doc["BUILD_RECEIPT.json"]
    require(emit["build_receipt"]["sha256"] == digest(raw["BUILD_RECEIPT.json"]), "build receipt bytes")
    require(emit["native_artifact"]["sha256"] == native_sha, "emitted native bytes")
    require(emit["candidate"] == candidate["candidate"] and emit["codegen_backend"] == "hia-direct" and
            emit["llvm_codegen_used"] is False and emit["external_assembler_used"] is False, "direct emit binding")
    require(build["context"] == context["context"] and build["candidate"] == candidate["candidate"], "build context/core")
    require(build["object_sha256"] == digest(raw["native.o"]), "retained object bytes")
    native = build["native_build"]
    require(native["ok"] is True and native["artifact_sha256"] == native_sha and
            native["artifact_bytes"] == len(raw["native.so"]), "native build binding")
    require(native["target"] == "x86_64-unknown-linux-gnu" and native["kind"] == "shared" and
            native["exports"] == [entry] and native["foreign_buffer_exports"] == [], "native ABI")
    require(native["binary_inventory"]["dynamic_exports"] == [entry] and
            native["binary_inventory"]["unresolved_imports"] == ["abort"], "native symbol inventory")
    require(raw["native.so"][:6] == b"\x7fELF\x02\x01" and
            struct.unpack_from("<HH", raw["native.so"], 16) == (3, 62), "ELF shared x86-64")
    statuses = {}
    for response_name, receipt_name, request_name in [
        ("CORE_VERIFY.json", "CORE_VERIFICATION_RECEIPT.json", "CORE_VERIFY_REQUEST.json"),
        ("NATIVE_VERIFY.json", "NATIVE_VERIFICATION_RECEIPT.json", "NATIVE_VERIFY_REQUEST.json")]:
        response, receipt, request = completed(doc[response_name]), doc[receipt_name], doc[request_name]
        require(response["verification_receipt"]["sha256"] == digest(raw[receipt_name]), "proof receipt bytes")
        require(response["checks"] == receipt["checks"], "proof envelope/receipt checks")
        require(request["context"] == context["context"] and request["candidate"] == candidate["candidate"], "proof request binding")
        for check in receipt["checks"]:
            subject = check["subject"]
            require(subject["candidate"] == candidate["candidate"] and subject["candidate_core_sha256"] == core_sha and
                    subject["context"] == context["context"], "proof subject binding")
            claim = check["claim"]
            require(claim not in statuses, "duplicate proof claim")
            statuses[claim] = check["status"]
            require(check["execution_authority_granted"] is False and check["global_safety_proved"] is False, "proof scope")
            if claim != "core_admission":
                require(subject["native_artifact"] == emit["native_artifact"] and
                        subject["build_receipt"] == emit["build_receipt"], "native proof bytes")
                evidence_name = "ENCODING_EVIDENCE.json" if claim == "encoding_check" else "LOWERING_EVIDENCE.json"
                require(check["evidence_artifact"]["sha256"] == digest(raw[evidence_name]), "proof evidence bytes")
    require(statuses == {"core_admission": "proved", "encoding_check": "proved", "lowering_refinement": "unsupported"},
            "this experiment is specific to the frozen unsupported shift profile")
    require("int.shr.checked" in doc["LOWERING_EVIDENCE.json"]["reason"], "retained unsupported reason")
    workload = doc["WORKLOAD.json"]
    require(workload["schema"] == "hepta.hia.agent.workload.v1" and workload["warmup_iterations"] == 0 and
            workload["repetitions"] == 1 and len(workload["cases"]) == 256, "frozen finite workload")
    for case in workload["cases"]:
        require(case["function"] == entry and case["expected"] ==
                {"status": "returned", "values": [reference(kind, case["arguments"])]}, "independent expected value")
    raw["BUNDLE.json"] = bundle_raw
    return raw, workload, statuses


def child(args):
    for label, limit in [(resource.RLIMIT_CPU, LIMITS["cpu_seconds"]),
                         (resource.RLIMIT_AS, LIMITS["address_space_bytes"]),
                         (resource.RLIMIT_FSIZE, LIMITS["file_size_bytes"]),
                         (resource.RLIMIT_NOFILE, LIMITS["open_files"]),
                         (resource.RLIMIT_STACK, LIMITS["stack_bytes"]),
                         (resource.RLIMIT_CORE, 0)]:
        resource.setrlimit(label, (limit, limit))
    raw, workload, statuses = inspect(args.inputs, args.module, args.expected_native_sha256, args.expected_bundle_sha256)
    require(platform.system() == "Linux" and platform.machine() == "x86_64" and struct.calcsize("P") == 8, "host ABI")
    require(digest(stable_read(args.inputs / "native.so")) == digest(raw["native.so"]), "preload byte identity")
    library = ctypes.CDLL(str(args.inputs / "native.so"), mode=os.RTLD_LOCAL | os.RTLD_NOW)
    function = getattr(library, "hcsn_renewal_" + args.module + "_q56")
    function.argtypes = [ctypes.c_uint64] * ARITY[args.module]
    function.restype = ctypes.c_uint64
    start = time.monotonic_ns()
    mismatches = 0
    for index, case in enumerate(workload["cases"]):
        actual = function(*case["arguments"])
        expected = reference(args.module, case["arguments"])
        mismatches += actual != expected
        print(json.dumps({"kind": "call", "index": index, "arguments": case["arguments"],
                          "actual": actual, "expected": expected, "equal": actual == expected}, separators=(",", ":")))
    print(json.dumps({"kind": "summary", "pid": os.getpid(), "native_calls": 256,
                      "mismatches": mismatches, "loop_wall_ns": time.monotonic_ns() - start,
                      "proof_statuses": statuses, "native_refinement_qualified": False, "adopted": False}))
    return int(mismatches != 0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--module", choices=ARITY, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--expected-native-sha256", required=True)
    parser.add_argument("--expected-bundle-sha256", required=True)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    args.inputs = args.inputs.resolve()
    if args.child:
        return child(args)
    require(args.output is not None, "new output directory required")
    raw, _, statuses = inspect(args.inputs, args.module, args.expected_native_sha256, args.expected_bundle_sha256)
    args.output.mkdir(parents=False, exist_ok=False)
    inputs = args.output.resolve() / "inputs"
    inputs.mkdir()
    for name, value in raw.items():
        (inputs / name).write_bytes(value)
        (inputs / name).chmod(0o400)
    script = stable_read(Path(__file__).resolve())
    (inputs / "run_native_experiment.py").write_bytes(script)
    admission = {"schema": "hepta.hcsn-renewal.bounded-native-research.v1", "module": args.module,
                 "purpose": "finite research experiment; independent native refinement unsupported",
                 "proof_statuses": statuses, "native_refinement_qualified": False, "adopted": False,
                 "frozen_bundle_sha256": args.expected_bundle_sha256,
                 "limits": LIMITS, "files": {name: digest(value) for name, value in raw.items()},
                 "runner_sha256": digest(script)}
    (args.output / "EXPERIMENT.json").write_text(json.dumps(admission, indent=2) + "\n")
    command = [sys.executable, "-I", str(inputs / "run_native_experiment.py"), "--child", "--module", args.module,
               "--inputs", str(inputs), "--expected-native-sha256", args.expected_native_sha256,
               "--expected-bundle-sha256", args.expected_bundle_sha256]
    process = subprocess.Popen(command, cwd=args.output, env={"PATH": os.defpath, "LC_ALL": "C"},
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    try:
        stdout, stderr = process.communicate(timeout=20)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        stdout, stderr = process.communicate()
    require(len(stdout) <= 1024 * 1024 and len(stderr) <= 65536, "bounded output")
    (args.output / "CALLS.jsonl").write_bytes(stdout)
    (args.output / "stderr.txt").write_bytes(stderr)
    records = [parse(line) for line in stdout.splitlines()]
    summary = records[-1] if records and records[-1].get("kind") == "summary" else None
    result = {"schema": "hepta.hcsn-renewal.native-experiment-result.v1", "module": args.module,
              "exit_code": process.returncode, "child_pid": process.pid, "summary": summary,
              "native_refinement_qualified": False, "adopted": False,
              "calls_sha256": digest(stdout), "stderr_sha256": digest(stderr)}
    (args.output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))
    require(process.returncode == 0 and summary and summary["native_calls"] == 256 and summary["mismatches"] == 0,
            "native experiment did not pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
