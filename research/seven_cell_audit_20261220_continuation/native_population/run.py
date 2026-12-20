"""Persist the tested native owner fixture, including its cold process.

Evidence-preservation supplement, not a new independent quality sample.
Run from a frozen source tree with an externally retained manifest.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

from hepta_cells.component_types import Budget, CellError, Partition, digest
from hepta_cells.deterministic import NumericAlgorithm
from hepta_cells.lifecycle import CellOwner
from hepta_cells.native_temporal_component import NativeTemporalComponent
from hepta_cells.native_temporal_runtime import NativeTemporalRuntime
from hepta_cells.population import LINEAGES, CellSpec, PopulationPlan
from hepta_cells.population_session import PopulationSessions
from hepta_cells.stem_contract import TimeContract

COEFFICIENTS = ((64, 768), (512, -256))
BUDGET = Budget(max_elapsed_ms=60000)
LIBRARY_SHA = "d3147671163fc34e17f01646d11fc86b1c4702577c0654951e647fa52ef5d9e3"
REQUESTS = (("early", 1000), ("late", 9000000))
FIRST = [1.0, 0.0, None, -0.5]
NEXT = [0.25, None, 0.5, 1.0]


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_source(expected):
    root = Path(__file__).resolve().parents[3]
    manifest = root / "SOURCE_MANIFEST.json"
    if sha(manifest) != expected:
        raise ValueError("source manifest differs from its external pin")
    record = json.loads(manifest.read_text())
    for relative, identity in record["files"].items():
        if sha(root / relative) != identity:
            raise ValueError("source differs: " + relative)
    if record["library_sha256"] != LIBRARY_SHA:
        raise ValueError("source manifest names a different native build")
    for name, module in tuple(sys.modules.items()):
        if name == "hepta_cells" or name.startswith("hepta_cells."):
            location = Path(module.__file__).resolve()
            try:
                relative = str(location.relative_to(root))
            except ValueError as error:
                raise ValueError(
                    "imported component is outside the frozen tree"
                ) from error
            if relative not in record["files"]:
                raise ValueError(
                    "imported component is absent from the source manifest"
                )
    return record


def clock(boot):
    return TimeContract(4, "clock:native", "availability", boot, 2000000)


def model(native, run="train", start=1000, contract=None):
    return NativeTemporalComponent(
        native,
        "pred",
        COEFFICIENTS,
        run,
        clock("boot:one") if contract is None else contract,
        start,
    )


def event(component, cursor, offset, values):
    return {
        "operation": "observe",
        "event": {
            "cursor": cursor,
            "available_us": component.start_us + offset,
            "clock_identity": component.contract.clock_identity,
            "values": values,
        },
    }


class Loader:
    def __init__(self, native):
        self.native, self.origin = native, None

    def __call__(self, partition, binding):
        if partition.cell_id != "pred":
            return NumericAlgorithm("dot", binding["identity"]["bundle_digest"])
        retained = binding.get("execution_binding", self.origin)
        if retained is None:
            raise CellError("a new native request needs a clock origin")
        return model(
            self.native,
            partition.run_id,
            retained["start_us"],
            TimeContract(**retained["contract"]),
        )


def create_owner(path, native):
    loaded = {name.lower(): NumericAlgorithm("dot", digest(name)) for name in LINEAGES}
    loaded["pred"] = model(native)
    specs = tuple(
        CellSpec(
            name.lower(),
            name,
            "stateful_temporal" if name == "PRED" else "deterministic",
            "hia_rot2_be" if name == "PRED" else "numerical",
            loaded[name.lower()].identity.digest,
            "objective:" + name.lower(),
            budget=BUDGET,
        )
        for name in LINEAGES
    )
    plan = PopulationPlan(
        "native:principal", "native:agent", specs, max_plastic_cells=0
    )
    owner = CellOwner(path, population=plan)
    for name, component in loaded.items():
        owner.create(
            Partition(plan.principal_id, plan.agent_id, name, "train"),
            component,
            budget=BUDGET,
        )
    return owner


def export_owner(owner):
    tables = [
        "cells",
        "intents",
        "attempts",
        "history",
        "population_sessions",
        "population_session_members",
    ]
    return {
        table: [
            dict(row)
            for row in owner.db.execute(f'SELECT * FROM "{table}" ORDER BY rowid')
        ]
        for table in tables
    }


def cold(args):
    root, native = args.output, NativeTemporalRuntime(args.library, LIBRARY_SHA)
    owner = CellOwner(root / "owner.sqlite")
    try:
        sessions = PopulationSessions(owner, Loader(native))
        records = {}
        for request, start in REQUESTS:
            session = sessions.resume(request)
            component = sessions._component(session.snapshot["bindings"]["pred"])
            first = event(component, 0, 500000, FIRST)
            following = event(component, 1, 1500000, NEXT)
            replay = session.step("pred", "first", first)
            before = native.calls
            receipt = session.step("pred", "next", following)
            retry = session.step("pred", "next", following)
            if retry != receipt or native.calls != before + 1:
                raise AssertionError("exact cold retry reran the native transition")
            if (
                component.start_us != start
                or component.contract.boot_id != "boot:" + request
            ):
                raise AssertionError("cold resume replaced the retained request clock")
            records[request] = {
                "replay": replay,
                "next": receipt,
                "input": following,
                "binding": component.execution_binding,
                "snapshot": session.snapshot,
            }
        if native.calls != 2:
            raise AssertionError("cold suffix made an unexpected native call")
        result = {
            "schema": "hepta.native-owner-cold.v1",
            "requests": records,
            "native_calls": native.calls,
            "native_ns": native.native_ns,
            "pid": os.getpid(),
        }
        save(root / "OWNER_AFTER.json", export_owner(owner))
        save(root / "COLD_RESULT.json", result)
        return result
    finally:
        owner.close()


def run(args, source):
    args.output.mkdir(parents=True, exist_ok=False)
    root, native = args.output, NativeTemporalRuntime(args.library, LIBRARY_SHA)
    started = time.perf_counter()
    save(
        root / "INPUTS.json",
        {
            "schema": "hepta.native-owner-preservation.v1",
            "coefficients_q8": COEFFICIENTS,
            "time_unit_us": 1000000,
            "requests": REQUESTS,
            "first_offset_us": 500000,
            "next_offset_us": 1500000,
            "first_values": FIRST,
            "next_values": NEXT,
            "library_sha256": LIBRARY_SHA,
            "source_manifest_sha256": args.manifest_sha,
            "kind": "retained repetition of original unit fixture; not independent confirmation",
        },
    )
    shutil.copyfile(
        Path(__file__).resolve().parents[3] / "SOURCE_MANIFEST.json",
        root / "SOURCE_MANIFEST.json",
    )
    if sha(root / "SOURCE_MANIFEST.json") != args.manifest_sha:
        raise AssertionError("copied manifest differs from the external pin")
    owner = create_owner(root / "owner.sqlite", native)
    records = {}
    try:
        loader = Loader(native)
        sessions = PopulationSessions(owner, loader)
        for request, start in REQUESTS:
            loader.origin = {
                "contract": asdict(clock("boot:" + request)),
                "start_us": start,
            }
            session = sessions.open(request, {"task": "native-time"})
            component = sessions._component(session.snapshot["bindings"]["pred"])
            payload = event(component, 0, 500000, FIRST)
            records[request] = {
                "receipt": session.step("pred", "first", payload),
                "input": payload,
                "snapshot": session.snapshot,
            }
        save(
            root / "PREFIX_RESULT.json",
            {
                "requests": records,
                "native_calls": native.calls,
                "native_ns": native.native_ns,
                "pid": os.getpid(),
            },
        )
        save(root / "OWNER_BEFORE.json", export_owner(owner))
    finally:
        owner.close()
    shutil.copyfile(root / "owner.sqlite", root / "owner_before_child.sqlite")
    argv = [
        sys.executable,
        "-B",
        str(Path(__file__).resolve()),
        "--output",
        str(root),
        "--library",
        args.library,
        "--manifest-sha",
        args.manifest_sha,
        "--cold",
    ]
    save(
        root / "COLD_ARGV.json",
        {"argv": argv, "PYTHONPATH": os.environ.get("PYTHONPATH")},
    )
    child = subprocess.run(
        argv, capture_output=True, text=True, timeout=60, check=False
    )
    (root / "cold.stdout").write_text(child.stdout)
    (root / "cold.stderr").write_text(child.stderr)
    save(root / "COLD_PROCESS.json", {"returncode": child.returncode})
    if child.returncode != 0:
        raise RuntimeError("cold process failed; retained stderr and database")
    result = json.loads(child.stdout)
    for request, _ in REQUESTS:
        if result["requests"][request]["replay"] != records[request]["receipt"]:
            raise AssertionError("cold replay differs from the persisted first receipt")
    if result["pid"] == os.getpid() or native.calls != 2:
        raise AssertionError("cold process or prefix call accounting is incorrect")
    shutil.copyfile(root / "owner.sqlite", root / "owner_after_child.sqlite")
    outcome = {
        "schema": "hepta.native-owner-preservation-result.v1",
        "status": "PASS",
        "native_calls": native.calls + result["native_calls"],
        "requests": 2,
        "exact_replays": 4,
        "new_transitions": 4,
        "parent_pid": os.getpid(),
        "cold_pid": result["pid"],
        "elapsed_seconds": time.perf_counter() - started,
        "scope": "frozen PRED state in Python durable owner; other six roles frozen",
        "independent_transcript_review": "pending separate read-only reviewer",
    }
    save(root / "RESULT.json", outcome)
    save(
        root / "ARTIFACTS.json",
        {p.name: sha(p) for p in sorted(root.iterdir()) if p.is_file()},
    )
    return outcome


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--library", required=True)
    parser.add_argument("--manifest-sha", required=True)
    parser.add_argument("--cold", action="store_true")
    arguments = parser.parse_args()
    fixed_source = verify_source(arguments.manifest_sha)
    outcome = cold(arguments) if arguments.cold else run(arguments, fixed_source)
    verify_source(arguments.manifest_sha)
    print(json.dumps(outcome))
