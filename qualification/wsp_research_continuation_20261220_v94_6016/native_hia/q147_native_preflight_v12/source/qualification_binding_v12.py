# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Source-bound qualification inputs, never a production owner or quality test.

Public boundary cases and two already-frozen complete V11 endpoints are packed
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
    # These pinned task modules are imported only after the carrier verifies
    # their complete bytes and paths.  Constructing cases is part of the
    # authorized qualification, not part of source preparation.
    import preflight_contract_v12 as contract
    from rn32_target012_binding_v11 import PinnedRN32Endpoint
    from target012_binding_v1 import model, network_bytes, q_bytes

    cases = contract.qualification_cases()
    need([item["name"] for item in cases] == protocol["public_case_names"],
         "unchanged 23 public qualification cases")
    origins = []
    for name in protocol["retained_endpoint_order"]:
        identities = protocol["retained_inputs"][name]
        inputs = {role: checked_file(record["path"], record)
                  for role, record in identities.items()}
        binder = PinnedRN32Endpoint(name, inputs)
        parent_body, candidate_body = model(binder.parent), model(binder.candidate)
        parent_network, candidate_network = network_bytes(parent_body), network_bytes(candidate_body)
        need(q_bytes(parent_body) == binder.parent_q
             and pin(binder.parent_q) == protocol["original_center"]
             and pin(binder.parent) == protocol["original_parent"],
             "original complete E6 and original-center words, not current candidate center")
        image = contract.pack_original_center_image(parent_network, candidate_network, binder.parent_q)
        need(image[contract.CENTER_BASE:] == binder.parent_q
             and image[contract.PARENT_BASE:contract.CANDIDATE_BASE] == parent_network
             and image[contract.CANDIDATE_BASE:contract.CENTER_BASE] == candidate_network,
             "complete source-derived input fields")
        status, certificate = contract.reference_certificate(image)
        need(status == 0, "original radius gate must pass before all HIA effects")
        case_name = "retained_original_center_" + name
        cases.append({"name": case_name, "image": image, "certificate_bytes": contract.CERT_BYTES,
            "work_bytes": contract.WORK_BYTES, "expected_status": status,
            "expected_certificate": certificate})
        origins.append({"case_name": case_name, "endpoint": name,
            "source_roles": {role: pin(raw) for role, raw in inputs.items()},
            "archived_producer_provenance": binder.provenance,
            "parent_network": pin(parent_network), "candidate_network": pin(candidate_network),
            "original_center": pin(binder.parent_q), "complete_input": pin(image),
            "historical_quality_used": False, "fresh_Actor_calls": 0, "fresh_PMF_calls": 0,
            "scope": "authenticated retained inputs and exact norm only; no production owner/adoption"})
    need(len(cases) == 25 and [item["name"] for item in cases] == protocol["case_names"],
         "complete new 25-case scope")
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
    need(workload["foreign_buffer_exports"] == [{"function": protocol["entry"], "max_buffer_bytes": 70424}]
         and len(workload["cases"]) == len(cases) == 25, "exact frozen public entry and case count")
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
        need(0 < len(case["image"]) <= 70424 and 0 < case["certificate_bytes"] <= 640
             and 0 < case["work_bytes"] <= 8192, "positive bounded snapshot extents")
        need(row["expected"] == {"status": "returned", "values": [case["expected_status"]]},
             "only expected return status is declared; native certificate is independently observed")
        total += len(case["image"]) + case["certificate_bytes"] + case["work_bytes"]
    need(total <= protocol["snapshot_total_upper_bytes"] == 1981400
         and total < 33554432, "ordinary aggregate byte-snapshot budget")
    return {"snapshot_bytes": total, "snapshot_upper_bytes": 1981400,
        "cases": 25, "loans_per_case": 3, "caller_pointer_or_alias_fields": 0,
        "nonoverlap_boundary": "separate live native mmap objects plus actually selected ABI interval checks",
        "native_addresses_exposed_to_caller": False}
