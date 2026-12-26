"""Bind the published HIA gate to a fresh local slot. No live weights or service."""

import argparse
import hashlib
import json
import math
import os
import struct
from fractions import Fraction
from pathlib import Path

from hepta.hia_agent_service import HIAAgentService
from tools.hia_agent_native_qualification import Session, ToolClient

KERNEL = "19f731cde74951f46e5f7548fd375edd21da77b2246ff6d69df34cb2718b5256"
CORE = "391f836e8c10fa523639c26628b1ec970065d14ef0635d7ce85a77e41169f363"
ENTRY = "apply_bias3_with_exact_radius"
SLOT = "ieo/isolated-head"
PREFIX = "ndu-ieo-bias"
SOURCE = "702ac320c106ad03c19a03aef0370b80bd9ebb7d"
LOCATION = (
    "research/wsp_continuation_20261225_3b67/native_bias3_patch_v1/BIAS3_PATCH.hia"
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def wire(x):
    return (
        json.dumps(x, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n"
    ).encode()


def write(path, obj):
    with path.open("xb") as f:
        f.write(wire(obj))
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(path.parent, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def arguments(parent, proposal, radius, current=None):
    if current is None:
        current = parent
    if (
        not all(type(b) is bytes and len(b) == 32 for b in (parent, proposal, current))
        or parent[24:] != proposal[24:]
    ):
        raise ValueError("four original words required")
    raw = b"".join(
        parent[8 * i : 8 * i + 8] + proposal[8 * i : 8 * i + 8] for i in range(3)
    )
    return [
        {"bytes_hex": b.hex()}
        for b in (
            raw + struct.pack("<d", radius),
            parent,
            current,
            bytes(3168),
            bytes(8),
        )
    ]


def reference(args):
    packet, parent, now, scratch, dest = (bytes.fromhex(b["bytes_hex"]) for b in args)
    if tuple(map(len, (packet, parent, now, scratch, dest))) != (56, 32, 32, 3168, 8):
        return 3, now
    for i in range(4):
        item = parent[i * 8 : i * 8 + 8]
        if item != now[8 * i : 8 * i + 8]:
            return 5, now
        if not math.isfinite(struct.unpack("<d", item)[0]):
            return 1, now
    if any(packet[16 * i : 16 * i + 8] != parent[8 * i : 8 * i + 8] for i in range(3)):
        return 5, now
    nums = struct.unpack("<7d", packet)
    if not all(map(math.isfinite, nums)):
        return 1, now
    if packet[-1] & 128:
        return 4, now
    dist = sum((Fraction(nums[i]) - Fraction(nums[i + 1])) ** 2 for i in (0, 2, 4))
    if dist > Fraction(nums[-1]) ** 2:
        return 6, now
    return 0, b"".join(packet[j : j + 8] for j in (8, 24, 40)) + parent[-8:]


def controls():
    zero = struct.pack("<4d", -0.125, 0.0, -0.0, 1.0)
    changed = struct.pack("<4d", 0.125, 0.0, -0.0, 1.0)
    return [
        arguments(zero, changed, 0.25),
        arguments(zero, changed, math.nextafter(0.25, 0)),
        arguments(zero, changed, 0.25, parent_stale(zero)),
        arguments(changed, zero, 0.25),
    ]


def parent_stale(p):
    return p[:-8] + bytes([p[-8] ^ 1]) + p[-7:]


def service_at(work):
    return HIAAgentService(work / "service", artifact_roots=(str(work),))


def qualify(source, work):
    data = source.read_bytes()
    if sha(data) != KERNEL:
        raise ValueError("foreign gate")
    work.mkdir(mode=0o700)
    cases = controls()
    if [reference(x)[0] for x in cases] != [0, 6, 5, 0]:
        raise ArithmeticError("bad controls")
    workload = {
        "schema": "hepta.hia.agent.workload.v2",
        "foreign_buffer_exports": [{"function": ENTRY, "max_buffer_bytes": 3168}],
        "cases": [
            {
                "function": ENTRY,
                "arguments": a,
                "expected": {"status": "returned", "values": [reference(a)[0]]},
            }
            for a in cases
        ],
        "warmup_iterations": 0,
        "repetitions": 1,
    }
    write(work / "workload.json", workload)
    service = service_at(work)
    try:
        program = Session(ToolClient(service.call, validate=True), prefix=PREFIX)
        program.freeze(
            workload, budget={"max_candidates": 4, "max_total_wall_ms": 180000}
        )
        candidate = program.import_program(data.decode(), format="hia-asm.v1")
        core = program.verify(candidate)
        built = program.emit(candidate, receipts=[core["verification_receipt"]])
        encoded = program.encoding(candidate, built)
        receipts = [core["verification_receipt"], encoded["verification_receipt"]]
        meta = program.read_json(built["build_receipt"])
        if (
            not encoded["checks"]
            or any(x["status"] != "proved" for x in encoded["checks"])
            or meta["core_sha256"] != CORE
            or meta["foreign_buffer_exports"] != [[ENTRY, 3168]]
        ):
            raise ArithmeticError("source or encoding")
        print("core", meta["core_sha256"], flush=True)
        evaluated = program.evaluate(built, built, receipts=receipts)
        write(work / "evaluated.json", evaluated)
        if (
            evaluated["planned_workload_complete"] is not True
            or evaluated["termination_confirmed"] is not True
            or evaluated["outcome"] != "unchanged"
        ):
            raise ArithmeticError("qualification not complete")
        obs = program.read_json(evaluated["measurements"])["observations"]
        for row, case in zip(obs, cases, strict=True):
            code, expected = reference(case)
            for name in (
                "baseline_vm",
                "candidate_vm",
                "baseline_native",
                "candidate_native",
            ):
                x = row[name]
                if (
                    x["values"] != [code]
                    or x["status"] != "returned"
                    or x["buffers"][2]["sha256"] != sha(expected)
                ):
                    raise ArithmeticError("independent word check")
        print("four-way", len(obs), flush=True)
        adopted = program.client.result(
            "hia_adopt",
            program.arguments(
                target_slot=SLOT,
                expected_current={"generation": "0", "epoch": "0"},
                candidate_artifact=built["native_artifact"],
                evaluation_receipt=evaluated["evaluation_receipt"],
                verification_receipts=receipts,
            ),
        )
        if (
            adopted["target_slot"] != SLOT
            or adopted["active_artifact"] != built["native_artifact"]
        ):
            raise ArithmeticError("slot identity")
        write(
            work / "binding.json",
            {
                "installation": service.identities,
                "source": KERNEL,
                "core": CORE,
                "build": built,
                "adoption": adopted,
                "evaluation": evaluated["evaluation_receipt"],
                "controls": len(cases),
                "measurements": evaluated["measurements"],
            },
        )
        print("qualified", built["native_artifact"]["sha256"], flush=True)
    finally:
        service.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("work", type=Path)
    a = parser.parse_args()
    os.umask(0o077)
    qualify(a.source, a.work.resolve())
