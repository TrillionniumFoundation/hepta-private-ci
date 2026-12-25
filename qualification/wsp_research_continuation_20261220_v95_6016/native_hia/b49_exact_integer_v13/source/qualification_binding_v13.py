# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Source-bound qualification inputs, never a production owner or quality test.

New profile boundary cases and two already-frozen complete B49 endpoints are packed
only inside the separately approved live qualification.  The independent oracle
uses Python integers; no oracle result is supplied as the native norm input.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import stat
import struct


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def file_version(metadata):
    return tuple(getattr(metadata, name) for name in
        ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns",
         "st_mode", "st_uid", "st_gid", "st_nlink"))


def checked_file(path, identity):
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and stat.S_ISREG(before.st_mode)
         and before.st_nlink == 1 and before.st_size == identity["bytes"],
         "fixed regular source/input extent: " + path.name)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        need(file_version(os.fstat(stream.fileno())) == file_version(before), "opened source version")
        raw = stream.read(identity["bytes"] + 1)
    need(file_version(path.lstat()) == file_version(before)
         and pin(raw) == {key: identity[key] for key in ("bytes", "sha256")},
         "fixed complete source/input identity: " + path.name)
    return raw


def save(path, value):
    raw = value if type(value) is bytes else wire(value) + b"\n"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def build_bound_cases(protocol, output):
    """Pack the two exact existing B49 bodies; no model or quality evaluation."""
    import b49_contract_v13 as contract
    need(protocol["retained_endpoint_order"] == ["original_parent", "repaired_b49"],
         "fixed two existing body endpoints")
    sources, origins = {}, []
    for endpoint in protocol["retained_endpoint_order"]:
        roles = protocol["retained_inputs"][endpoint]
        need(set(roles) == {"parent_body196", "candidate_body196", "original_center49",
                           "previous_arithmetic_result", "previous_actual_producer_result"},
             "complete fixed byte/provenance roles")
        data = {name: checked_file(item["path"], item) for name, item in roles.items()}
        parent, candidate, center = data["parent_body196"], data["candidate_body196"], data["original_center49"]
        need(pin(parent) == protocol["original_parent"]
             and pin(center) == protocol["original_center"]
             and contract.center_bytes(parent) == center,
             "full original body and exact original-center byte extraction")
        image = contract.pack_actual_image(parent, candidate, endpoint=endpoint)
        need(image[64:1632] == parent and image[1632:3200] == candidate and image[3200:] == center,
             "complete new196/49 image offsets")
        sources[endpoint] = data
        origins.append({"case_name": "actual_original_parent196" if endpoint == "original_parent"
                        else "actual_repaired_B49_196",
            "endpoint": endpoint, "source_roles": {name: pin(raw) for name, raw in data.items()},
            "parent_body196": pin(parent), "candidate_body196": pin(candidate),
            "original_center49": pin(center), "complete_input": pin(image),
            "previous_producer_bytes_are_provenance_only": True,
            "historical_quality_used": False, "fresh_Actor_calls": 0, "fresh_PMF_calls": 0,
            "scope": "fixed body/center and native arithmetic qualification; no parameter owner or adoption"})
    need(sources["original_parent"]["parent_body196"] == sources["repaired_b49"]["parent_body196"],
         "same original parent for both endpoints")
    cases = contract.qualification_cases(sources["original_parent"]["parent_body196"],
                                         sources["repaired_b49"]["candidate_body196"])
    need(len(cases) == 13 and [row["name"] for row in cases] == protocol["case_names"]
         and [row["expected_status"] for row in cases] == protocol["expected_statuses"]
         and all(row["expected_status"] == 0 for row in cases[-2:]),
         "fixed13 cases and unchanged original radius before any HIA effects")
    index = []
    for number, case in enumerate(cases):
        stem = f"{number:02d}-{case['name']}"
        save(output / (stem + ".input.bin"), case["image"])
        save(output / (stem + ".oracle-certificate.bin"), case["expected_certificate"])
        index.append({"index": number, "name": case["name"], "image": pin(case["image"]),
            "certificate_bytes": case["certificate_bytes"], "work_bytes": case["work_bytes"],
            "expected_status": case["expected_status"],
            "expected_certificate": pin(case["expected_certificate"])})
    save(output / "CASE_INDEX.json", index)
    save(output / "ACTUAL_INPUT_ORIGIN_BINDING.json", origins)
    return cases, index, origins



def validate_wire_snapshots(cases, workload, protocol):
    """Only three fresh byte-snapshot values, never caller native pointers.

The actual pinned native runner creates three simultaneously live mmap objects
without MAP_FIXED; the actually selected reference ABI wrapper independently
checks every nonempty mutable-involving pair before entering Core.  The carrier
later requires a returned native status (ABI high word zero) for all cases.
"""
    need(set(workload) == {"schema", "foreign_buffer_exports", "cases", "warmup_iterations", "repetitions"}
         and workload["schema"] == "hepta.hia.agent.workload.v2"
         and workload["warmup_iterations"] == 0 and workload["repetitions"] == 1,
         "one fixed ordinary snapshot workload")
    need(workload["foreign_buffer_exports"] == [{"function": protocol["entry"], "max_buffer_bytes": 8192}]
         and len(workload["cases"]) == len(cases) == 13, "exact frozen public entry and case count")
    total = 0
    for case, row in zip(cases, workload["cases"]):
        need(set(row) == {"function", "arguments", "expected"}
             and row["function"] == protocol["entry"], "fixed case shape")
        args = row["arguments"]
        need(type(args) is list and len(args) == 3 and len({id(arg) for arg in args}) == 3,
             "three independent snapshot descriptors")
        need(set(args[0]) == {"bytes_hex"} and args[0]["bytes_hex"] == case["image"].hex()
             and args[1] == {"byte_length": case["certificate_bytes"], "fill_byte": 165}
             and args[2] == {"byte_length": case["work_bytes"], "fill_byte": 90},
             "complete image and distinct output/work snapshots; no pointer/alias fields")
        need(0 < len(case["image"]) <= 3592 and 0 < case["certificate_bytes"] <= 640
             and 0 < case["work_bytes"] <= 8192, "positive bounded snapshot extents")
        need(row["expected"] == {"status": "returned", "values": [case["expected_status"]]},
             "only expected return status is declared; native certificate is independently observed")
        total += len(case["image"]) + case["certificate_bytes"] + case["work_bytes"]
    need(total <= protocol["snapshot_total_upper_bytes"] == 161512
         and total < 33554432, "ordinary aggregate byte-snapshot budget")
    return {"snapshot_bytes": total, "snapshot_upper_bytes": 161512,
        "cases": 13, "loans_per_case": 3, "caller_pointer_or_alias_fields": 0,
        "nonoverlap_boundary": "separate live native mmap objects plus actually selected ABI interval checks",
        "native_addresses_exposed_to_caller": False}
