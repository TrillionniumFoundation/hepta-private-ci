# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""After-only byte/integer audit of the one original V12 qualification.

Only stdlib, fixed saved ZIP and index. No task/compiler/model module import,
HIA/VM/native call, fixture generation, solver, Actor, PMF or parameter write.
The native owner retained hashes of complete buffers; native certificate bytes
are not newly captured. This audit compares those hashes with complete exact
certificates independently reconstructed from the already-saved input words.
"""
import base64
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import struct
import sys
import time
import zipfile

ARCHIVE = {"bytes": 1860206, "sha256": "ad95ca7cf2c2c2d8b37a61bbb3298778ab609e19ce8dbf922321089872d0da8b"}
INDEX = {"bytes": 28604, "sha256": "166744f9e778549e6ccf315c12cbf14f9cab7def63d743fd56241e30e5a46d2c"}
ORIGINAL_RESULT = {"bytes": 22340, "sha256": "21d5ca73419e54a417a77e019e961b72d5866eebdc0583d928f3c3c2f36ff5ed"}
ORIGINAL_PROTOCOL_SHA = "b72aa6cd150e1eccffd0f645d9d024fcde09db382c29a139afcda401e58dddcb"
CENTER_SHA = "1683cd02a039d9d16d714418496a2aa9c5694cef270740bef3df2b49da54d38d"
Q = tuple(j for i in range(3) for j in (*range(4128 + 48*i, 4176 + 48*i), 4320+i))
EDITABLE = set(Q)
P = 501547100544088579179142412049
THRESHOLD = P << 2048
MAX_U64 = (1 << 64) - 1
HEADER = (int.from_bytes(b"HPQ147V1", "little"), 1, 4324, 147, 64, 2148, 264, 0)
CERT_MAGIC = int.from_bytes(b"HPQ147C1", "little")


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def wire(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def finite(word):
    return ((word >> 52) & 2047) != 2047


def units(word):
    exponent = (word >> 52) & 2047
    need(exponent != 2047, "finite binary64 integer units")
    fraction = word & ((1 << 52) - 1)
    magnitude = fraction if exponent == 0 else ((1 << 52) + fraction) * (1 << (exponent - 1))
    return -magnitude if word >= 1 << 63 else magnitude


def expected_certificate(image, cert_size, work_size):
    unchanged = b"\xa5" * cert_size
    if len(image) != 70424 or cert_size != 640 or work_size != 8192:
        return 1, unchanged
    if struct.unpack_from("<8Q", image) != HEADER:
        return 2, unchanged
    parent = struct.unpack_from("<4324Q", image, 64)
    candidate = struct.unpack_from("<4324Q", image, 34656)
    center = struct.unpack_from("<147Q", image, 69248)

    def certificate(status, network, protected, centers, qwords, failure=0, index=MAX_U64, total=0):
        need(0 <= total < 1 << 4224, "complete finite output width")
        return struct.pack("<14Q", CERT_MAGIC, 1, status, network, protected, centers, qwords,
                           66, 2148, 4224, failure, index, 0, 0) + total.to_bytes(528, "little")

    protected = 0
    for index, (a, b) in enumerate(zip(parent, candidate)):
        if not finite(a) or not finite(b):
            return 3, certificate(3, index, protected, 0, 0, 1, index)
        if index not in EDITABLE:
            if a != b:
                return 4, certificate(4, index, protected, 0, 0, 2, index)
            protected += 1
    need(protected == 4177, "exact full protected set")
    for index, word in enumerate(center):
        if not finite(word):
            return 3, certificate(3, 4324, 4177, index, 0, 3, index)
    total = 0
    for logical, offset in enumerate(Q):
        difference = units(candidate[offset]) - units(center[logical])
        total += difference * difference
    need(total < 1 << 4206, "finite147 mathematical width")
    if total <= THRESHOLD:
        return 0, certificate(0, 4324, 4177, 147, 147, total=total)
    digit = ((total ^ THRESHOLD).bit_length() - 1) // 16
    return 6, certificate(6, 4324, 4177, 147, 147, 7, digit, total)


def audit(archive_path, index_path):
    start = time.monotonic()
    def budget():
        need(time.monotonic() - start < 25, "bounded after-only audit")
    raw_index = index_path.read_bytes()
    need(pin(raw_index) == INDEX, "exact original independently pinned index")
    index = json.loads(raw_index)
    need(archive_path.stat().st_size == ARCHIVE["bytes"], "fixed archive extent")
    digest = sha256()
    with archive_path.open("rb") as stream:
        while block := stream.read(65536):
            digest.update(block)
    need(digest.hexdigest() == ARCHIVE["sha256"], "whole original archive identity")
    need(index["original_count"] == 166 and index["original_bytes"] == 26854927
         and index["original_result_sha256"] == ORIGINAL_RESULT["sha256"]
         and index["new_native_or_model_or_owner_calls"] == index["original_files_written"] == 0,
         "original completed byte-only export")
    records = index["records"]
    members = {row["path"]: row for row in records}
    need(len(members) == len(records) == 166, "unique complete original inventory")
    with zipfile.ZipFile(archive_path) as z:
        need(len(z.namelist()) == len(set(z.namelist())) == 167
             and set(z.namelist()) == set(members) | {"EXPORT_MANIFEST.json"}, "all original members and export manifest")
        original_bytes = 0
        for name, expected in members.items():
            budget()
            need(z.getinfo(name).file_size == expected["bytes"], "member extent")
            digest, size = sha256(), 0
            with z.open(name) as stream:
                while block := stream.read(65536):
                    digest.update(block)
                    size += len(block)
            need(size == expected["bytes"] and digest.hexdigest() == expected["sha256"], "complete original member SHA and CRC")
            original_bytes += size
        manifest = json.loads(z.read("EXPORT_MANIFEST.json"))
        need(manifest["records"] == records and manifest["original_count"] == 166
             and original_bytes == 26854927 == manifest["original_bytes"], "embedded and independent manifests agree")

        def raw(name):
            return z.read(name)

        def body(name):
            return json.loads(raw(name))

        result_raw = raw("RESULT.json")
        need(pin(result_raw) == ORIGINAL_RESULT, "actual result identity")
        result, measurement = json.loads(result_raw), body("MEASUREMENTS.json")
        receipt, evaluation, costs = body("EVALUATION_RECEIPT.json"), body("EVALUATE_RESULT.json"), body("FULL_COST_LEDGER.json")
        context = body("CONTEXT_REF.json")
        need(result["completed"] is True and result["passed"] is True
             and result["protocol"]["sha256"] == ORIGINAL_PROTOCOL_SHA
             and result["native_calls_confirmed"] == result["VM_cases_confirmed"] == 50
             and result["Actor_calls"] == result["PMF_calls"] == result["solver_calls"]
                 == result["parameter_transactions"] == 0, "exact completed source-bound scope")
        for key, filename in (("measurements", "MEASUREMENTS.json"),
                              ("evaluation_receipt", "EVALUATION_RECEIPT.json"),
                              ("full_cost_ledger", "FULL_COST_LEDGER.json")):
            need(result["result_refs"][key] == evaluation[key]
                 and sha256(raw(filename)).hexdigest() == evaluation[key]["sha256"], "same authority issued full artifact")
        need(receipt["measurements"] == evaluation["measurements"] and receipt["full_cost_ledger"] == evaluation["full_cost_ledger"],
             "original result/measurement/cost join")
        need(receipt["context"] == measurement["context"] == costs["context"] == context
             and receipt["planned_workload_complete"] is receipt["termination_confirmed"] is True
             and measurement["planned_workload_complete"] is True
             and receipt["outcome"] == measurement["outcome"] == "unchanged"
             and costs["entries_truncated"] is False, "complete context-bound termination and cost prefix")
        need(receipt["baseline_core_sha256"] == receipt["candidate_core_sha256"], "same complete canonical Core")
        core_sha = receipt["baseline_core_sha256"]
        for role in ("baseline", "candidate"):
            need(sha256(raw(role + ".PARSED_CORE.json")).hexdigest() == core_sha, "actual original parser output")
            build = body(role + ".BUILD_RECEIPT.json")
            need(build["context"] == context and build["core_sha256"] == core_sha
                 and build["installation"] == receipt["installation"]
                 and build["native_artifact"] == measurement[role + "_artifact"]
                 and sha256(raw(role + ".native.so")).hexdigest() == build["native_artifact"]["sha256"],
                 "whole original emitted native image")
        need(raw("baseline.native.so") == raw("candidate.native.so"), "same-source native identity")
        selections = [body(f"SELECTION_{i:02d}.json") for i in range(1, 17)]
        need(selections == result["actual_selection_checks"], "all actual selection checks")
        for row in selections:
            need(row["installation"] == receipt["installation"]
                 and row["selected_byte_wrapper_owner"] is row["active_byte_wrapper_owner"] is None
                 and row["byte_wrapper_native_identity_hex"] == ""
                 and row["reference_wrapper_actually_selected"] is True and row["selectors_modified"] is False,
                 "reference wrapper actually selected; no override/fallback")
        journal = [json.loads(line) for line in raw("HIA_CALLS.jsonl").splitlines()]
        intents = [row for row in journal if row["phase"] == "intent"]
        responses = [row for row in journal if row["phase"] == "response"]
        need([r["sequence"] for r in intents] == [r["sequence"] for r in responses] == list(range(1, 85))
             and Counter(row["tool"] for row in intents) == result["actual_HIA_calls"]
             and all(row["response"]["status"] == "completed" for row in responses)
             and all(row["phase"] in {"intent", "response", "carrier_return_before_postcheck"} for row in journal),
             "all84 normal original tool calls; no lost/unknown request or hidden operation")
        for intent, response in zip(intents, responses):
            need(intent["tool"] == response["tool"] and intent["arguments"] == response["arguments"], "original request/response identity")

        case_index, workload = body("cases/CASE_INDEX.json"), body("WORKLOAD.json")
        need(len(case_index) == len(workload["cases"]) == measurement["planned_cases"] == 25,
             "complete fixed case inventory")
        expected = []
        for number, record in enumerate(case_index):
            budget()
            need(record["index"] == number, "original case order")
            stem = f"cases/{number:02d}-{record['name']}"
            image, oracle = raw(stem + ".input.bin"), raw(stem + ".oracle-certificate.bin")
            need(pin(image) == record["image"] and pin(oracle) == record["expected_certificate"], "original full saved case input/oracle")
            status, rebuilt = expected_certificate(image, record["certificate_bytes"], record["work_bytes"])
            need(status == record["expected_status"] and rebuilt == oracle, "independent exact saved-input certificate reconstruction")
            case = workload["cases"][number]
            need(case["arguments"] == [{"bytes_hex": image.hex()},
                {"byte_length": record["certificate_bytes"], "fill_byte": 165},
                {"byte_length": record["work_bytes"], "fill_byte": 90}]
                and case["expected"] == {"status": "returned", "values": [status]}, "complete actual immutable workload inputs")
            if record["name"].startswith("retained_original_center_"):
                need(len(image) == 70424 and sha256(image[69248:]).hexdigest() == CENTER_SHA and status == 0,
                     "original actual E6 center and exact original radius gate")
            expected.append((record, image, oracle, status))
        need([r[0]["name"] for r in expected[-2:]] == ["retained_original_center_guard_rn32_v92", "retained_original_center_naive_rn32_v91"],
             "exact two previously frozen endpoints")
        checks, maximum_steps, native_calls, native_wall = [], 0, 0, 0
        for role in ("baseline", "candidate"):
            vm = measurement["reference_runs"][role]
            native = measurement["native_runs"][role]["normal"]
            for run in (vm, native):
                need(run["status"] == "returned" and run["termination_confirmed"] is True
                     and run["returncode"] == 0 and run["report"]["complete"] is True
                     and run["report"]["planned_cases"] == run["report"]["completed_cases"] == 25
                     and run["report"]["warmup"] == 0 and run["report"]["repetitions"] == 1,
                     "complete original child report")
            need(vm["report"]["native_code_executed"] is False and native["report"]["measured_calls"] == 25
                 and measurement["native_runs"][role]["traps"] == [], "fixed50 native calls and50 VM cases")
            native_calls += native["report"]["measured_calls"]
            native_wall += int(native["wall_ns"])
            for number, (record, image, oracle, status) in enumerate(expected):
                v, n = vm["report"]["observations"][number], native["report"]["observations"][number]
                need(v["status"] == n["status"] == "returned" and v["values"] == n["values"] == [status]
                     and n["mismatch"] is False and "abi_status" not in n, "actual native ABI and Core return")
                need(v["buffers"] == n["buffers"] and len(n["buffers"]) == 3, "all complete actual buffer observations")
                need(n["buffers"][0] == {"argument": 0, "kind": "readbuf", "byte_length": len(image), "sha256": sha256(image).hexdigest()}
                     and n["buffers"][1] == {"argument": 1, "kind": "mutbuf", "byte_length": len(oracle), "sha256": sha256(oracle).hexdigest()},
                     "unchanged image and full native/VM certificate SHA")
                need(native["buffer_snapshots"][number] == {"case": number, "buffers": n["buffers"]}, "actual parent-owned native post-exit bytes")
                need(v["ledger"]["external_buffers"]["distinct_roots"] == 3
                     and v["ledger"]["program_sha256"] == core_sha
                     and 0 < v["ledger"]["steps"] <= 2634997, "actual disjoint VM roots and proven step upper bound")
                maximum_steps = max(maximum_steps, v["ledger"]["steps"])
                checks.append({"role": role, "index": number, "name": record["name"],
                    "status": status, "certificate_bytes": len(oracle),
                    "actual_certificate_sha256": n["buffers"][1]["sha256"], "VM_steps": v["ledger"]["steps"]})
        need(native_calls == 50 and len(checks) == 50 and native_wall == int(costs["native_child_wall_ns"]), "exact actual calls and native child wall cost")
        histogram = dict(sorted(Counter(row["status"] for row in checks).items()))
        output = {"schema": "hepta.wsp.q147-preflight-saved-evidence-audit.v12", "completed": True,
            "archive": ARCHIVE, "index": INDEX, "original_result": ORIGINAL_RESULT,
            "original_file_count": 166, "ZIP_member_count_with_export_manifest": 167,
            "original_bytes_streamed": original_bytes, "all_original_SHA_and_CRC_verified": True,
            "original_VM_cases": 50, "original_native_calls": 50,
            "original_native_processes": 2, "original_reference_processes": 2,
            "original_certificate_comparisons": 100, "full640_certificate_comparisons": 96,
            "intentional639_extent_comparisons": 4, "public_cases": 23, "actual_original_center_cases": 2,
            "actual_max_VM_steps": maximum_steps, "proved_source_VM_upper_bound": 2634997,
            "official_VM_limit_per_case": 10000000, "actual_native_child_wall_ns": str(native_wall),
            "native_child_wall_budget_ns": "120000000000", "source_native_artifact": pin(raw("candidate.native.so")),
            "original_qualification_wall_seconds": result["wall_seconds"],
            "original_parent_CPU_seconds": result["parent_CPU_seconds"],
            "original_children_user_seconds": result["children_user_seconds"],
            "original_children_system_seconds": result["children_system_seconds"],
            "source_center_authentication_remains_host_side": True,
            "native_buffer_content_checks_use_owner_snapshot_SHA256": True,
            "raw_native_certificate_words_recaptured": False,
            "after_only_exact_python_integer_oracle_reconstructions": 25,
            "new_HIA_VM_native_Actor_PMF_solver_parameter_calls": 0,
            "status_histogram_per50_role_cases": histogram, "checks": checks,
            "elapsed_seconds": time.monotonic() - start}
        budget()
        return output


def main():
    need(len(sys.argv) == 4, "fixed ZIP, fixed INDEX and new audit-output directory")
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    destination = Path(sys.argv[3])
    destination.mkdir(mode=0o700)
    result = audit(Path(sys.argv[1]), Path(sys.argv[2]))
    result["audit_source"] = pin(Path(__file__).read_bytes())
    with (destination / "RESULT.json").open("xb") as stream:
        stream.write(wire(result)); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps({key: result[key] for key in ("completed", "original_file_count", "original_VM_cases",
        "original_native_calls", "full640_certificate_comparisons", "intentional639_extent_comparisons",
        "new_HIA_VM_native_Actor_PMF_solver_parameter_calls", "elapsed_seconds")}, sort_keys=True))


if __name__ == "__main__":
    main()
