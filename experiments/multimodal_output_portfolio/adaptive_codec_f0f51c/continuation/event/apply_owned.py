"""Durable HIA slot invocations and read-only replay of their exact retained bytes."""

import argparse
import json
import os
from pathlib import Path

from hepta.hia_owned_leases import OwnedSlotLeases
from tools.hia_agent_native_qualification import Session, ToolClient

from owner_patch import (
    CORE,
    ENTRY,
    KERNEL,
    SLOT,
    controls,
    reference,
    service_at,
    sha,
    wire,
    write,
)


def qualified(work, service):
    binding = json.loads((work / "binding.json").read_text())
    adoption = binding["adoption"]
    if (
        binding["core"] != CORE
        or binding["source"] != KERNEL
        or binding["installation"] != service.identities
        or binding["controls"] != 4
        or adoption["target_slot"] != SLOT
        or adoption["active_artifact"] != binding["build"]["native_artifact"]
    ):
        raise ArithmeticError("different service or source")
    return binding


def run(work, manifest, mode):
    service = service_at(work)
    try:
        binding = qualified(work, service)
        source = manifest.read_bytes()
        spec = json.loads(source)
        if (
            source != wire(spec)
            or spec.get("kernel") != KERNEL
            or not spec.get("calls")
        ):
            raise ValueError("no canonical invocation list")
        items = spec["calls"]
        if len({c["key"] for c in items}) != len(items):
            raise ValueError("invocation key collision")
        binding["manifest"] = sha(source)
        identity = "head-" + binding["manifest"][:24]
        base = work / identity
        obs = OwnedSlotLeases.observe(service, identity, binding)
        if mode == "inspect":
            return {
                "state": obs["state"],
                "pending": len(obs["pending_invocations"]),
                "complete": obs["completed_invocations"],
                "closed": obs["closed"],
            }
        first = mode == "invoke"
        if first:
            if obs["exists"]:
                raise ValueError("original binding already exists")
            base.mkdir(mode=0o700)
            write(base / "plan.json", spec)
        else:
            if (
                not obs["closed"]
                or obs["completed_invocations"] != len(items)
                or obs["pending_invocations"]
                or (base / "plan.json").read_bytes() != source
            ):
                raise ValueError("no complete receipt set")
        bound = binding["adoption"]
        owner = service.owned_slot_leases(identity, binding)
        reader = Session(ToolClient(service.call, validate=True), prefix="head-read")
        key = "bias"
        expected = {
            "target_slot": SLOT,
            "expected_generation": bound["current"]["generation"],
            "expected_artifact": bound["active_artifact"],
        }
        if first:
            owner.acquire(key, **expected)
        records = []
        for entry in items:
            req = entry["key"]
            args = entry["args"]
            code, target = reference(args)
            if code != entry["status"] or sha(target) != entry["expected"]:
                raise ValueError("reference changed")
            r = owner.invoke(key, req, ENTRY, args)
            if (
                r["status"] != "returned"
                or r["values"] != [code]
                or r["termination_confirmed"] is not True
                or r["artifact"] != bound["active_artifact"]
                or r["generation"] != expected["expected_generation"]
                or len(r["buffers"]) != 5
            ):
                raise ArithmeticError("write rejected or wrong receipt")
            words = None
            for i, v in enumerate(r["buffers"]):
                raw = reader.read(v["artifact"])
                if (
                    v["argument"] != i
                    or v["sha256"] != sha(raw)
                    or v["artifact"]["sha256"] != sha(raw)
                    or len(raw) != len(bytes.fromhex(args[i]["bytes_hex"]))
                ):
                    raise ArithmeticError("buffer mismatch")
                if i < 2 and raw.hex() != args[i]["bytes_hex"]:
                    raise ArithmeticError("read-only input changed")
                if i == 2:
                    if raw != target:
                        raise ArithmeticError("exact model check")
                    words = raw
                if (
                    i == 4
                    and code in (0, 6)
                    and int.from_bytes(raw, "little") != int(code == 0)
                ):
                    raise ArithmeticError("exact distance relation")
            item = {
                "key": req,
                "status": code,
                "value": words.hex(),
                "receipt": sha(wire(r)),
            }
            records.append(item)
        if first:
            release = owner.release(key)
            if (
                not release["released"]
                or not owner.close(expected_acquisitions={key: expected})["closed"]
            ):
                raise ArithmeticError("incomplete release")
            write(base / "records.json", records)
        elif wire(records) != (base / "records.json").read_bytes():
            raise ArithmeticError("different retained bytes")
        after = OwnedSlotLeases.observe(service, identity, binding)
        if (
            not after["closed"]
            or after["pending_invocations"]
            or after["completed_invocations"] != len(items)
            or len(after["leases"]) != 1
            or after["leases"][0]["state"] != "released"
        ):
            raise ArithmeticError("unresolved lease")
        public = {
            "mode": mode,
            "count": len(records),
            "manifest": sha(source),
            "records": sha(wire(records)),
            "native": bound["active_artifact"]["sha256"],
            "generation": bound["current"]["generation"],
            "installation": binding["installation"],
            "core": CORE,
            "kernel": KERNEL,
            "cold": not first,
            "closed": True,
            "complete": after["completed_invocations"],
            "pending": 0,
        }
        return public
    finally:
        service.close()


def make(key, args):
    code, value = reference(args)
    return {"key": key, "args": args, "status": code, "expected": sha(value)}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("manifest", type=Path)
    p.add_argument("mode", choices=("controls", "invoke", "inspect", "replay"))
    a = p.parse_args()
    os.umask(0o077)
    if a.mode == "controls":
        write(
            a.manifest,
            {
                "kernel": KERNEL,
                "calls": [make(f"c{i}", x) for i, x in enumerate(controls())],
            },
        )
    else:
        print(wire(run(a.work.resolve(), a.manifest, a.mode)).decode(), end="")
