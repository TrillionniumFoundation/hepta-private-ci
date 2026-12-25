#!/usr/bin/env python3
"""New, post-outcome recovery qualification of a fixed retained native kernel.

Do not run until this source and PROTOCOL.json have been published. This does
not reconstruct the lost first readback, provide a blind test, run a HIA job,
or compare performance. Outputs and the durable journal are exclusive-create.
"""
from __future__ import annotations

import argparse
import ctypes
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import sys
import tempfile
import time
import uuid


IMAGE_SHA256 = "31229fdb90d170d9e0cd7089d5d2d3287dd2530f4c1732bfcf297692ca6c9206"
WORKLOAD_SHA256 = "000bd8b87ad1af8c0c6c6d6e42a85f567bd228a7763ac812d9368568787d4cea"
U32_BASE = 1 << 32
PLANNED_CASES = 376


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def identity(data: bytes) -> dict:
    return {"bytes": len(data), "sha256": sha256(data)}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def reference(arguments: list[int]) -> tuple[int, list[dict]]:
    """Independently decode high-value/low-cost words and use strict comparison.

    Iterating in index order and replacing only on strictly greater value
    implements the lowest-index tie rule without the native rank construction.
    """
    budget, allowed, *packed_words = arguments
    winner = 4
    greatest = None
    decoded = []
    for index, packed in enumerate(packed_words):
        value, cost = divmod(packed, U32_BASE)
        enabled = (allowed // (1 << index)) % 2 == 1
        affordable = cost <= budget
        feasible = enabled and affordable
        decoded.append({
            "index": index,
            "value_raw_q16_16": str(value),
            "cost_upper_bound": str(cost),
            "enabled": enabled,
            "affordable": affordable,
            "feasible": feasible,
        })
        if feasible and (greatest is None or value > greatest):
            winner, greatest = index, value
    return winner, decoded


def admit_workload(data: bytes) -> tuple[list[dict], list[str]]:
    require(sha256(data) == WORKLOAD_SHA256, "Workload digest differs from the fixed source")
    workload = json.loads(data)
    require(workload.get("schema") == "hepta.hia.agent.workload.v1", "Unexpected workload schema")
    require(workload.get("warmup_iterations") == 0 and workload.get("repetitions") == 1,
            "Unexpected original workload repetition settings")
    cases = workload.get("cases")
    require(isinstance(cases, list) and len(cases) == PLANNED_CASES, "Expected exactly 376 cases")
    fingerprints = []
    unique_arguments = set()
    for case in cases:
        require(case.get("function") == "choose", "Unexpected entry function")
        arguments = case.get("arguments")
        require(isinstance(arguments, list) and len(arguments) == 6, "Expected six ABI arguments")
        require(all(type(value) is int for value in arguments), "Arguments must be exact Python integers")
        widths = [32, 8, 64, 64, 64, 64]
        require(all(0 <= value < (1 << bits) for value, bits in zip(arguments, widths)),
                "Argument outside its unsigned ABI range")
        unique_arguments.add(tuple(arguments))
        canonical = json.dumps({"function": "choose", "arguments_decimal_strings": [str(x) for x in arguments]},
                               sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
        fingerprints.append(sha256(canonical))
    require(len(unique_arguments) == PLANNED_CASES, "The 376 argument tuples must be unique")
    require(len(set(fingerprints)) == PLANNED_CASES, "Case fingerprints must be unique")
    return cases, fingerprints


def admit_image(data: bytes) -> dict:
    require(sha256(data) == IMAGE_SHA256, "Native image digest differs from the fixed retained artifact")
    require(len(data) >= 64 and data[:4] == b"\x7fELF", "Expected an ELF image")
    require(data[4:7] == bytes([2, 1, 1]), "Expected ELF64 little-endian version 1")
    require(data[7] in (0, 3), "Unexpected ELF OS ABI")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    require(header[1] == 3 and header[2] == 62, "Expected ET_DYN for x86-64")
    require(header[3] == 1 and header[8] == 64, "Unexpected ELF header version or size")
    section_offset, section_entry_size, section_count = header[6], header[11], header[12]
    require(section_entry_size == 64 and section_count > 0, "Unexpected section table layout")
    require(section_offset + section_entry_size * section_count <= len(data), "Section table outside image")
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, section_offset + i * section_entry_size)
                for i in range(section_count)]
    matching = []
    for section in sections:
        if section[1] != 11:  # SHT_DYNSYM
            continue
        offset, size, link, stride = section[4], section[5], section[6], section[9]
        require(stride == 24 and size % stride == 0 and offset + size <= len(data), "Invalid dynamic symbol table")
        require(link < len(sections), "Invalid dynamic string-table link")
        strings = sections[link]
        require(strings[1] == 3 and strings[4] + strings[5] <= len(data), "Invalid dynamic string table")
        table = data[strings[4]:strings[4] + strings[5]]
        for position in range(offset, offset + size, stride):
            name, info, other, section_index, value, symbol_size = struct.unpack_from("<IBBHQQ", data, position)
            require(name < len(table), "Invalid dynamic symbol name offset")
            end = table.find(b"\0", name)
            require(end >= 0, "Unterminated dynamic symbol name")
            if table[name:end] != b"choose":
                continue
            require(info >> 4 == 1 and info & 15 == 2 and other & 3 == 0,
                    "choose must be a default-visible global function")
            require(0 < section_index < len(sections), "choose must be defined in the image")
            code = sections[section_index]
            require(code[2] & 6 == 6, "choose must lie in an allocated executable section")
            require(code[3] <= value < code[3] + code[5], "choose symbol lies outside its section")
            require(symbol_size > 0 and value + symbol_size <= code[3] + code[5], "Invalid choose function extent")
            matching.append({"name": "choose", "value": value, "bytes": symbol_size,
                             "binding": "GLOBAL", "kind": "FUNC", "visibility": "DEFAULT"})
    require(len(matching) == 1, "Expected exactly one exported choose function")
    return {"class": "ELF64", "endianness": "little", "type": "ET_DYN", "machine": "x86_64",
            "export": matching[0], "scope": "format and symbol admission; not an independent ISA proof"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New JSON result path; its .cases.jsonl journal must also be absent")
    args = parser.parse_args()
    output = args.output.resolve()
    journal_path = output.with_name(output.name + ".cases.jsonl")
    if output.exists() or journal_path.exists():
        raise FileExistsError("Refusing to overwrite an existing result or journal")
    require(output.parent.is_dir(), "Output directory must already exist")
    here = Path(__file__).resolve().parent
    kernel = here.parent / "hia_portfolio_kernel_20261220"
    source_path, protocol_path = Path(__file__).resolve(), here / "PROTOCOL.json"
    image_path = kernel / "originals/native_image.elf.bin"
    workload_path = kernel / "workload.json"
    run_id = str(uuid.uuid4())
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    rows = []
    result = {
        "schema": "hepta.ndu.hia-recovery-requalification.v1",
        "run_id": run_id,
        "started_at_utc": utc_now(),
        "prior_outcomes_known": True,
        "blind_test": False,
        "reconstruction_of_lost_original_run": False,
        "performance_comparison": False,
        "remote_hia_job_created": False,
        "planned_cases": PLANNED_CASES,
        "complete": False,
        "passed": False,
        "cases": rows,
    }
    # Exclusive creation is the concurrency guard. Even a failed run consumes
    # this journal name; neither an old report nor an old journal is overwritten.
    with journal_path.open("x", encoding="utf8") as journal:
        sequence = 0
        def record(event: dict) -> None:
            nonlocal sequence
            journal.write(json.dumps({"sequence": sequence, "run_id": run_id, **event},
                                     ensure_ascii=False, sort_keys=True) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
            sequence += 1
        record({"event": "started", "started_at_utc": result["started_at_utc"], "prior_outcomes_known": True})
        try:
            source_bytes, protocol_bytes = source_path.read_bytes(), protocol_path.read_bytes()
            protocol = json.loads(protocol_bytes)
            require(protocol["checker_source"]["sha256"] == sha256(source_bytes), "Source does not match published protocol pin")
            require(protocol["inputs"]["native_image"]["sha256"] == IMAGE_SHA256 and
                    protocol["inputs"]["workload"]["sha256"] == WORKLOAD_SHA256 and
                    protocol["planned_native_calls"] == PLANNED_CASES, "Protocol scope differs from fixed checker")
            require(platform.system() == "Linux" and platform.machine() == "x86_64", "Expected Linux x86_64")
            require(sys.byteorder == "little", "Expected little-endian host")
            require([ctypes.sizeof(t) for t in (ctypes.c_void_p, ctypes.c_uint8, ctypes.c_uint32, ctypes.c_uint64)] == [8, 1, 4, 8],
                    "Unexpected ctypes ABI widths")
            workload_bytes, image_bytes = workload_path.read_bytes(), image_path.read_bytes()
            cases, fingerprints = admit_workload(workload_bytes)
            elf = admit_image(image_bytes)
            sources = {"checker": identity(source_bytes), "protocol": identity(protocol_bytes),
                       "workload": identity(workload_bytes), "native_image": identity(image_bytes)}
            result.update({"sources": sources, "elf_admission": elf,
                           "environment": {"system": platform.system(), "machine": platform.machine(),
                                           "python": platform.python_version(), "libc": list(platform.libc_ver()),
                                           "pointer_bytes": ctypes.sizeof(ctypes.c_void_p)},
                           "unique_argument_tuples": len(cases), "unique_case_fingerprints": len(set(fingerprints))})
            record({"event": "admitted", "sources": sources, "elf": elf, "cases": len(cases)})
            # Load a byte-identical private snapshot, preventing an intervening
            # modification of the published input path from changing loaded bytes.
            with tempfile.TemporaryDirectory(prefix="hia_requalification_") as temporary:
                snapshot = Path(temporary) / "retained_native.so"
                with snapshot.open("xb") as handle:
                    handle.write(image_bytes)
                require(sha256(snapshot.read_bytes()) == IMAGE_SHA256, "Snapshot digest mismatch")
                library = ctypes.CDLL(str(snapshot), mode=os.RTLD_LOCAL | os.RTLD_NOW)
                choose = library.choose
                choose.argtypes = [ctypes.c_uint32, ctypes.c_uint8] + [ctypes.c_uint64] * 4
                choose.restype = ctypes.c_uint32
                for index, (case, fingerprint) in enumerate(zip(cases, fingerprints)):
                    arguments = case["arguments"]
                    expected, decoded = reference(arguments)
                    row = {
                        "case_index": index,
                        "case_id": f"case-{index:03d}-{fingerprint}",
                        "input_fingerprint_sha256": fingerprint,
                        "function": "choose",
                        "arguments_decimal_strings": [str(value) for value in arguments],
                        "budget_decimal": str(arguments[0]),
                        "allowed_mask_u8": arguments[1],
                        "decoded_actions": decoded,
                        "reference_result_u32": expected,
                        "workload_expected_annotation": case.get("expected"),
                        "workload_annotation_matches_reference": case.get("expected") == {"status": "returned", "values": [expected]},
                        "source_sha256": {key: value["sha256"] for key, value in sources.items()},
                    }
                    record({"event": "case_started", **row})
                    try:
                        row["actual_result_u32"] = int(choose(*arguments))
                        row["native_status"] = "returned"
                        row["native_matches_reference"] = row["actual_result_u32"] == expected
                    except Exception as error:
                        row.update({"actual_result_u32": None, "native_status": "python_exception",
                                    "native_matches_reference": False, "error_type": type(error).__name__})
                    rows.append(row)
                    record({"event": "case_result", **row})
            unchanged = {
                "checker": sha256(source_path.read_bytes()) == sources["checker"]["sha256"],
                "protocol": sha256(protocol_path.read_bytes()) == sources["protocol"]["sha256"],
                "workload": sha256(workload_path.read_bytes()) == WORKLOAD_SHA256,
                "native_image": sha256(image_path.read_bytes()) == IMAGE_SHA256,
            }
            native_mismatches = [row["case_id"] for row in rows if not row["native_matches_reference"]]
            annotation_mismatches = [row["case_id"] for row in rows if not row["workload_annotation_matches_reference"]]
            result.update({"complete": len(rows) == PLANNED_CASES,
                           "native_calls_attempted": len(rows),
                           "native_returns": sum(row["native_status"] == "returned" for row in rows),
                           "native_mismatch_count": len(native_mismatches),
                           "native_mismatch_case_ids": native_mismatches,
                           "annotation_mismatch_count": len(annotation_mismatches),
                           "annotation_mismatch_case_ids": annotation_mismatches,
                           "input_identity_unchanged_after_calls": unchanged,
                           "passed": len(rows) == PLANNED_CASES and not native_mismatches and not annotation_mismatches and all(unchanged.values())})
        except Exception as error:
            result.update({"failure_type": type(error).__name__, "failure_message": str(error).replace(str(here), "[STUDY_DIR]").replace(str(kernel), "[KERNEL_DIR]"),
                           "native_calls_recorded": len(rows)})
        result.update({"finished_at_utc": utc_now(),
                       "checks_and_case_logging_wall_seconds": time.perf_counter() - started_wall,
                       "checks_and_case_logging_cpu_seconds": time.process_time() - started_cpu,
                       "timing_scope": "Python qualification through input checks, snapshot, native calls and per-case logging; excludes final report serialization and final journal entries; not kernel speed or a performance comparison"})
        record({"event": "result_prepared", "complete": result["complete"], "passed": result["passed"], "case_rows": len(rows)})
        with output.open("x", encoding="utf8") as handle:
            json.dump(result, handle, ensure_ascii=False, sort_keys=True, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        record({"event": "result_saved", "output": output.name, "output_identity": identity(output.read_bytes())})
    print(json.dumps({"run_id": run_id, "complete": result["complete"], "passed": result["passed"],
                      "case_rows": len(rows), "output": output.name, "journal": journal_path.name}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
