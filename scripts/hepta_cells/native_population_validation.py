"""Real POSIX/Rust process integration of one frozen Q12 MEM in seven lineages.

This invokes the supplied measured native driver. No fake kernel, training,
seven-competency assertion, production admission or performance claim is used.
"""

import argparse
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback

from . import native_memory_operations as adapter
from .component_types import (
    Budget,
    CellError,
    Partition,
    PendingExecution,
    StepContext,
    digest,
)
from .deterministic import NumericAlgorithm
from .lifecycle import CellOwner
from .native_memory_port import NativeMemoryArtifacts, native_memory_cell, require
from .population import CellSpec, LINEAGES, PopulationPlan
from .population_session import PopulationSessions


def save(path, value):
    with path.open("xb") as stream:
        stream.write(adapter.encode(value))


def snapshot(root):
    return {
        str(p.relative_to(root)): adapter.sha(p.read_bytes())
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def sources():
    root = Path(__file__).parent
    return {p.name: adapter.sha(p.read_bytes()) for p in sorted(root.glob("*.py"))}


class FaultPort:
    """Validation-only transport faults outside the unmodified adapter."""

    def __init__(self, port, mode):
        self.port, self.mode = port, mode

    def invoke(self, invocation):
        if self.mode == "missing":
            raise ConnectionError("injected failure before native enrollment")
        self.port.invoke(invocation)
        if self.mode == "unmeasured":
            os._exit(76)  # Real caller death: CellOwner cannot invent full elapsed.
        raise ConnectionError(
            "injected caller ACK loss after retained native completion"
        )

    def readback(self, invocation):
        return self.port.readback(invocation)


def fixture(root, artifacts, budget, mode=None):
    def component(part, binding=None):
        if part.cell_id == "mem":
            value = native_memory_cell(
                artifacts, root / "native", root / "owner.sqlite", part, budget=budget
            )
            if mode in ("ack-loss", "unmeasured", "missing"):
                value.port = FaultPort(value.port, mode)
            return value
        return NumericAlgorithm(
            "dot", digest(["native-population-frozen-placeholder-v1", part.cell_id])
        )

    if (root / "owner.sqlite").exists():
        return CellOwner(root / "owner.sqlite"), component
    boot = {
        lineage.lower(): Partition(
            "principal:native-study", "agent:native-study", lineage.lower(), "boot"
        )
        for lineage in LINEAGES
    }
    cells = {name: component(part) for name, part in boot.items()}
    specs = tuple(
        CellSpec(
            name,
            name.upper(),
            "deterministic",
            "tool_wrapper" if name == "mem" else "numerical",
            value.identity.digest,
            "native:qualification-only",
            budget=budget,
            total_work_units=budget.max_work_units * 20,
        )
        for name, value in cells.items()
    )
    owner = CellOwner(
        root / "owner.sqlite",
        population=PopulationPlan(
            "principal:native-study", "agent:native-study", specs, max_plastic_cells=0
        ),
    )
    for name, value in cells.items():
        owner.create(
            boot[name],
            value,
            budget=budget,
            total_work_units=budget.max_work_units * 20,
        )
    return owner, component


def worker(root, mode):
    config = json.loads((root / "CONFIG.json").read_bytes())
    artifacts = NativeMemoryArtifacts(
        *(config[k] for k in ("binary", "model", "manifest", "build_evidence"))
    )
    require(
        artifacts.descriptor == config["artifacts"]
        and sources() == config["source_sha256"],
        "frozen validation inputs changed",
    )
    budget = Budget(**config["budget"])
    owner, load = fixture(root, artifacts, budget, mode)
    mapping = {
        "resume": "normal",
        "ack-loss": "ack",
        "recover": "ack",
        "repeat": "ack",
        "unmeasured-readback": "unmeasured",
        "missing-readback": "missing",
        "negative": "missing",
    }
    request = "request:" + mapping.get(mode, mode)
    arguments = dict(features_q12=[2048] * artifacts.descriptor["shape"][0])
    sessions = PopulationSessions(owner, load)
    try:
        session = (
            sessions.resume(request)
            if mode in mapping and mode != "ack-loss"
            else sessions.open(request, arguments)
        )
        report = dict(
            mode=mode,
            process_id=os.getpid(),
            python=platform.python_version(),
            snapshot=session.snapshot,
            plan=owner.population_plan.record(),
            serving_admission=False,
        )
        if mode in ("recover", "unmeasured-readback", "missing-readback"):
            try:
                report["receipt"] = session.reconcile("mem", "read:1")
                require(
                    mode == "recover",
                    "unmeasured or missing operation unexpectedly settled",
                )
            except PendingExecution as error:
                require(
                    mode != "recover",
                    "known-cost native readback failed: " + str(error),
                )
                report["pending"] = str(error)
        elif mode == "negative":
            part, component = session._bound("mem")
            invocation = component._invocation(
                arguments,
                StepContext(part, "read:1", component.identity, None, budget, 0),
            )
            component.port._validate(
                invocation
            )  # Real retained pending baseline; no enrollment or execution.
            report["valid_pending_control"] = True
            mutations = {
                "tool_name": "wrong",
                "tool_digest": "a" * 64,
                "partition_digest": "a" * 64,
                "component_digest": "a" * 64,
                "epoch": 1,
                "request_id": "wrong",
                "operation_id": "a" * 64,
                "max_work_units": budget.max_work_units - 1,
                "deadline_ms": budget.max_elapsed_ms - 1,
                "arguments": {"features_q12": [4097] * len(arguments["features_q12"])},
            }
            report["rejections"] = []
            for key, value in mutations.items():
                try:
                    component.port.invoke(replace(invocation, **{key: value}))
                except CellError:
                    report["rejections"].append(key)
                else:
                    raise AssertionError("changed invocation was accepted: " + key)
            low_budget = replace(
                budget,
                max_work_units=adapter.work_units(artifacts.descriptor["shape"]) - 1,
            )
            low_root = root / "underbudget"
            low_root.mkdir()
            low_owner, low_load = fixture(low_root, artifacts, low_budget)
            try:
                low_session = PopulationSessions(low_owner, low_load).open(
                    "request:low", arguments
                )
                try:
                    low_session.step("mem", "read:1", arguments)
                except PendingExecution:
                    require(
                        not (low_root / "native").exists(),
                        "underbudget call enrolled or executed",
                    )
                    report["underbudget_pending_without_native_effect"] = True
                else:
                    raise AssertionError("insufficient native work budget was accepted")
            finally:
                low_owner.close()
        else:
            try:
                report["receipt"] = session.step("mem", "read:1", arguments)
                require(
                    mode not in ("ack-loss", "missing"),
                    "injected ACK loss did not remain pending",
                )
            except PendingExecution as error:
                require(
                    mode in ("ack-loss", "missing"),
                    "unexpected pending normal call: " + str(error),
                )
                report["pending"] = str(error)
            if mode == "resume":
                report["next_receipt"] = session.step(
                    "mem",
                    "read:2",
                    dict(features_q12=[-2048] * len(arguments["features_q12"])),
                )
        report["attempts"] = owner.attempts(session.partition("mem"), "read:1")
        report["owner_state"] = json.loads(
            owner._cell(session.partition("mem"))["state"]
        )
        print(json.dumps(report, allow_nan=False), flush=True)
        return 0
    finally:
        owner.close()


def run(args):
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    artifacts = NativeMemoryArtifacts(
        args.binary, args.model, args.manifest, args.build_evidence
    )
    budget = Budget(
        max_work_units=adapter.work_units(artifacts.descriptor["shape"]),
        max_elapsed_ms=30000,
    )
    config = dict(
        binary=str(args.binary.resolve()),
        model=str(args.model.resolve()),
        manifest=str(args.manifest.resolve()),
        build_evidence=str(args.build_evidence.resolve()),
        artifacts=artifacts.descriptor,
        budget=asdict(budget),
        source_sha256=sources(),
    )
    save(root / "CONFIG.json", config)
    owner, _ = fixture(root, artifacts, budget)
    owner.close()
    result = dict(
        schema="hepta.native-population-validation.v1",
        passed=False,
        checks=[],
        child_processes=[],
        scope="one frozen native MEM tool in a seven-lineage plan; six placeholders; no learned competence or serving admission",
    )

    def call(mode, expected=0):
        started = time.monotonic_ns()
        process = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "hepta_cells.native_population_validation",
                "--worker",
                mode,
                "--output",
                str(root),
            ],
            capture_output=True,
            timeout=90,
        )
        (root / (mode + ".stdout")).write_bytes(process.stdout)
        (root / (mode + ".stderr")).write_bytes(process.stderr)
        metadata = dict(
            mode=mode,
            exit_code=process.returncode,
            wall_ns=time.monotonic_ns() - started,
            stdout_sha256=adapter.sha(process.stdout),
            stderr_sha256=adapter.sha(process.stderr),
        )
        save(root / (mode + ".process.json"), metadata)
        result["child_processes"].append(metadata)
        require(
            process.returncode == expected,
            mode + " failed: " + process.stderr.decode(errors="replace")[-3000:],
        )
        return json.loads(process.stdout) if process.stdout else None

    def native(receipt):
        return receipt["output"]["receipt"]

    try:
        normal = call("normal")
        require(
            normal["receipt"]["status"] == "committed"
            and normal["owner_state"] == {"completed": 1},
            "normal native owner call failed",
        )
        first = native(normal["receipt"])
        require(
            first["raw_output"]["sequence_after"] == 1
            and first["raw_output"]["owner_executions"] == 1,
            "first native sequence differs",
        )
        require(
            first["caller_component_digest"]
            == normal["snapshot"]["bindings"]["mem"]["identity_digest"]
            and first["caller_component_digest"] != first["native_component_digest"],
            "caller/native identities were conflated",
        )
        resumed = call("resume")
        require(
            resumed["snapshot"] == normal["snapshot"]
            and resumed["receipt"] == normal["receipt"]
            and resumed["process_id"] != normal["process_id"],
            "cold request did not retain the original combination",
        )
        next_use = native(resumed["next_receipt"])
        require(
            next_use["raw_output"]["sequence_before"] == 1
            and next_use["raw_output"]["sequence_after"] == 2
            and next_use["native_component_digest"] == first["native_component_digest"]
            and resumed["owner_state"] == {"completed": 2},
            "next use lost native owner continuity",
        )
        result["checks"].append(
            "normal and cold resumed next-use preserve exact artifact/session; duplicate request does not tick"
        )
        ack = call("ack-loss")
        require(
            "pending" in ack and ack["owner_state"] == {"completed": 0},
            "ACK loss incorrectly advanced Python state",
        )
        retained = snapshot(root / "native")
        recovered = call("recover")
        require(
            snapshot(root / "native") == retained
            and recovered["owner_state"] == {"completed": 1},
            "readback reran or failed to settle",
        )
        original = [
            r["elapsed_ns"] for r in ack["attempts"] if r["phase"] == "invocation"
        ]
        require(
            len(original) == 1
            and recovered["receipt"]["elapsed_ns"] == original[0]
            and original[0]
            >= native(recovered["receipt"])["original_cost"]["elapsed_ns"],
            "readback substituted child wall time for full invoke",
        )
        repeated = call("repeat")
        require(
            repeated["receipt"] == recovered["receipt"]
            and snapshot(root / "native") == retained,
            "settled request replay changed native state",
        )
        result["checks"].append(
            "lost ACK recovers the original full owner cost; readback/replay never enroll or execute"
        )
        new = call("new")
        fresh = native(new["receipt"])
        require(
            fresh["raw_output"]["sequence_after"] == 1
            and fresh["request"]["partition_digest"]
            != first["request"]["partition_digest"],
            "new request inherited another native scope",
        )
        result["checks"].append(
            "new request gets a separate partition/epoch native owner"
        )
        call("unmeasured", 76)
        retained = snapshot(root / "native")
        unknown = call("unmeasured-readback")
        require(
            "pending" in unknown
            and unknown["owner_state"] == {"completed": 0}
            and snapshot(root / "native") == retained
            and not any(r["phase"] == "invocation" for r in unknown["attempts"]),
            "unmeasured caller death invented original cost",
        )
        result["checks"].append(
            "actual caller process death after native completion remains pending without full original elapsed"
        )
        call("missing")
        retained = snapshot(root / "native")
        missing = call("missing-readback")
        require(
            "pending" in missing and snapshot(root / "native") == retained,
            "missing outcome triggered enrollment or execution",
        )
        rejected = call("negative")
        require(
            rejected["valid_pending_control"]
            and len(rejected["rejections"]) == 10
            and rejected["underbudget_pending_without_native_effect"]
            and snapshot(root / "native") == retained,
            "identity/budget rejection changed native state",
        )
        result["checks"].append(
            "missing original outcome stays pending; all invocation bindings and insufficient work reject before native execution"
        )
        require(
            not list(root.rglob("*.sqlite-wal")),
            "owner WAL remains after all invocation/readback processes exit",
        )
        result["checks"].append(
            "all read-only handles close explicitly; final SQLite state requires no uncollected WAL"
        )
        require(sources() == config["source_sha256"], "validation source changed")
        result.update(
            passed=True,
            receipts=[
                normal["receipt"],
                resumed["next_receipt"],
                recovered["receipt"],
                new["receipt"],
            ],
            owner_invocation_cost_ns=[
                r["elapsed_ns"]
                for r in (
                    normal["receipt"],
                    resumed["next_receipt"],
                    recovered["receipt"],
                    new["receipt"],
                )
            ],
            serving_admission=False,
            performance_benefit_claimed=False,
            automatic_unknown_recovery=False,
        )
    except Exception:
        result["error"] = traceback.format_exc()
    save(root / "RESULT.json", result)
    print(
        json.dumps({k: result[k] for k in ("passed", "checks")}, ensure_ascii=False),
        flush=True,
    )
    return 0 if result["passed"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("binary", "model", "manifest", "build-evidence"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--worker",
        choices=(
            "normal",
            "resume",
            "ack-loss",
            "recover",
            "repeat",
            "new",
            "unmeasured",
            "unmeasured-readback",
            "missing",
            "missing-readback",
            "negative",
        ),
    )
    args = parser.parse_args()
    return worker(args.output.resolve(), args.worker) if args.worker else run(args)


if __name__ == "__main__":
    raise SystemExit(main())
