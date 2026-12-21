"""Actual CellOwner live/cold and explicit post-native/pre-commit crash qualification.

Run four separate processes: live, cold, pending-kill (expected exit 79), pending-cold.
No Python transition substitute, accepting qualification callback or readback result.
"""

import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import time
import traceback

DIRECTORY = Path(__file__).resolve().parent
REPOSITORY = DIRECTORY.parents[3]
sys.path.insert(0, str(REPOSITORY))
sys.path.insert(0, str(REPOSITORY / "scripts"))

from build import COMPILER_SHA, SOURCES, require, sha, write
from owner_fixture import BUDGET, CUE, component, create_population, describe, partition, payload, source_manifest
from scripts.hepta_cells.component_types import PendingExecution, RequestConflict
from scripts.hepta_cells.lifecycle import CellOwner
from scripts.hepta_cells.native_persistent_runtime import NativePersistentRuntime


def read(path):
    return json.loads(path.read_bytes())


def check_read(receipt, cue):
    require(receipt["status"] == "committed" and receipt["state_applied"], "real owner commit")
    out = receipt["output"]
    require(out["accepted"] and out["read_valid"] == 1 and out["values_q24"] == cue, "owner exact first cue")


def same_state(owner, part, saved):
    require(owner.checkpoint(part)["state"] == saved["state"], "rejected request changed owner state")


def live(args, native):
    owner = create_population(CellOwner, args.evidence / "owner.sqlite", native)
    part, model = partition(), component(native)
    inputs, receipts = {}, {}
    try:
        for name, operation, sequence in (("first", "write", 1), ("hold", "hold", 2), ("read", "read", 3)):
            inputs[name] = payload(owner.checkpoint(part), operation, sequence, CUE if operation == "write" else None)
            receipts[name] = owner.step(part, model, name, inputs[name])
            if name == "first":
                write(args.evidence / "WRITE_CHECKPOINT.json", owner.checkpoint(part))
        check_read(receipts["read"], CUE)
        calls = native.calls
        require(owner.step(part, model, "first", inputs["first"]) == receipts["first"] and native.calls == calls, "live historical replay")
        frozen = owner.checkpoint(part)
        for name, changes, expected, increment in (
            ("stale-checkpoint", {"source_checkpoint_sha256": inputs["first"]["source_checkpoint_sha256"]}, "stale_checkpoint", 0),
            ("stale-owner", {"owner_epoch": 1}, "stale_owner_epoch", 0),
            ("stale-native-revision", {"revision": 2}, "stale_kernel_state", 1),
            ("occupied", {"operation": "write", "values_q24": [0] * len(CUE)}, "occupied_write", 1),
        ):
            inputs[name] = dict(payload(frozen, "hold", 4), **changes)
            before = native.calls
            receipts[name] = owner.step(part, model, name, inputs[name])
            require(receipts[name]["output"]["reason"] == expected and not receipts[name]["output"]["accepted"]
                    and native.calls == before + increment, "predeclared owner rejection")
            same_state(owner, part, frozen)
        conflict = dict(inputs["first"], values_q24=[0] * len(CUE))
        try:
            owner.step(part, model, "first", conflict)
        except RequestConflict:
            receipts["request-conflict"] = {"observed": "RequestConflict"}
        else:
            raise AssertionError("owner accepted changed arguments for an original request")
        reset_part, reset_model = partition("reset"), component(native, "reset")
        owner.create(reset_part, reset_model, budget=BUDGET, total_work_units=10000)
        reset_receipts = []
        for sequence, operation, cue in ((1, "write", CUE), (2, "reset", None), (3, "read", None),
                                         (4, "write", [-x for x in CUE]), (5, "read", None)):
            value = payload(owner.checkpoint(reset_part), operation, sequence, cue)
            receipt = owner.step(reset_part, reset_model, "reset:" + str(sequence), value)
            reset_receipts.append(dict(payload=value, receipt=receipt))
            if sequence == 3:
                require(receipt["output"]["read_valid"] == 0 and receipt["output"]["values_q24"] == [0] * len(CUE), "explicit reset clears")
            if sequence == 5:
                check_read(receipt, [-x for x in CUE])
        return dict(binding=describe(part, model), inputs=inputs, receipts=receipts,
                    reset_sequence=reset_receipts, checkpoint=owner.checkpoint(part), native_calls=native.calls)
    finally:
        owner.close()


def cold(args, native):
    prior = read(args.evidence / "live.json")
    owner, part, model = CellOwner(args.evidence / "owner.sqlite"), partition(), component(native)
    try:
        require(owner.population_plan is not None and owner.checkpoint(part) == prior["checkpoint"], "retained owner checkpoint and population")
        replay = owner.step(part, model, "first", prior["inputs"]["first"])
        require(replay == prior["receipts"]["first"] and native.calls == 0, "cold historical replay without HIA")
        value = payload(owner.checkpoint(part), "read", 4)
        actual = owner.step(part, model, "cold-read", value)
        check_read(actual, CUE)
        repeated = owner.step(part, model, "cold-read", value)
        require(repeated == actual and native.calls == 1, "cold exact replay without additional HIA")
        retained = read(args.evidence / "WRITE_CHECKPOINT.json")
        restored = owner.restore(part, model, retained["digest"], model.identity.digest)
        require(restored["state"] == retained["state"] and restored["epoch"] == 1, "original owner checkpoint restore")
        stale = dict(payload(restored, "read", 2), owner_epoch=0)
        rejected = owner.step(part, model, "before-restore-epoch", stale)
        require(rejected["output"]["reason"] == "stale_owner_epoch" and native.calls == 1, "old lifecycle epoch rejected")
        restored_read = owner.step(part, model, "restored-read", payload(owner.checkpoint(part), "read", 2))
        check_read(restored_read, CUE)
        require(native.calls == 2, "only two new cold native calls")
        return dict(replay=replay, cold_read=actual, repeated=repeated, restored=restored,
                    stale_owner=rejected, restored_read=restored_read,
                    checkpoint=owner.checkpoint(part), native_calls=native.calls)
    finally:
        owner.close()


def pending_kill(args, native):
    owner, part, model = CellOwner(args.evidence / "owner.sqlite"), partition("pending"), component(native, "pending")
    owner.create(part, model, budget=BUDGET, total_work_units=10000)
    saved = owner.checkpoint(part)
    request = payload(saved, "write", 1, CUE)
    write(args.evidence / "PENDING_INPUT.json", dict(checkpoint=saved, payload=request, request_id="pending:first"))
    def crash_before_owner_commit(target, request_id, identity, result, elapsed_ns):
        require(target == part and request_id == "pending:first" and identity == model.identity
                and result.output["accepted"] and native.calls == 1, "real native result before settlement")
        with (args.evidence / "PENDING_NATIVE_RETURN.json").open("x") as stream:
            json.dump(dict(native_status=result.output["native_status"], native_calls=native.calls,
                           injection="os._exit(79) at original owner._settle entry after real native result"), stream)
            stream.flush()
            os.fsync(stream.fileno())
        os._exit(79)

    owner._settle = crash_before_owner_commit
    owner.step(part, model, "pending:first", request)
    raise AssertionError("crash injection was not reached")


def pending_cold(args, native):
    saved = read(args.evidence / "PENDING_INPUT.json")
    observed = read(args.evidence / "PENDING_NATIVE_RETURN.json")
    require(observed["native_calls"] == 1 and observed["native_status"] == 80 + 8 * len(CUE), "real call before explicit process exit")
    owner, part, model = CellOwner(args.evidence / "owner.sqlite"), partition("pending"), component(native, "pending")
    rejected = []
    try:
        for name, action in (
            ("same-request", lambda: owner.step(part, model, "pending:first", saved["payload"])),
            ("new-request", lambda: owner.step(part, model, "pending:other", saved["payload"])),
            ("checkpoint", lambda: owner.checkpoint(part)),
            ("unknown-readback", lambda: owner.reconcile(part, model, "pending:first", lambda _: None)),
        ):
            try:
                action()
            except PendingExecution:
                rejected.append(name)
            else:
                raise AssertionError("pending operation was not retained: " + name)
        status = owner.status(part)
        row = owner.db.execute("SELECT state FROM cells WHERE partition=?", (part.digest,)).fetchone()
        require(json.loads(row["state"]) == saved["checkpoint"]["state"] and status["pending"] == ["pending:first"]
                and status["remaining_work_units"] == 10000 - BUDGET.max_work_units and native.calls == 0, "pending state and reservation retained")
        return dict(rejected=rejected, owner_status=status, attempts=owner.attempts(part, "pending:first"), native_calls=native.calls,
                    original_state_retained=True, native_outcome_not_used_as_readback=True)
    finally:
        owner.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("live", "cold", "pending-kill", "pending-cold"), required=True)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--numeric-evidence", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    if args.phase == "live":
        args.evidence.mkdir(parents=True, exist_ok=False)
    require(args.evidence.is_dir() and not (args.evidence / (args.phase + ".json")).exists(), "new phase output")
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    report = dict(schema="hepta.persistent-memory-owner.qualification.v1", phase=args.phase, status="FAIL", pid=os.getpid())
    try:
        manifest = source_manifest(REPOSITORY, DIRECTORY)
        if args.phase == "live":
            write(args.evidence / "OWNER_SOURCE_MANIFEST.json", manifest)
        else:
            require(manifest == read(args.evidence / "OWNER_SOURCE_MANIFEST.json"), "frozen owner source inputs")
        build, numeric = read(args.build / "BUILD_RESULT.json"), read(args.numeric_evidence / "QUALIFICATION.json")
        require(build["status"] == numeric["status"] == "PASS" and build["compiler_sha256"] == COMPILER_SHA
                and build["library_sha256"] == numeric["library_sha256"]
                and build["source_files"] == {name: sha(DIRECTORY / name) for name in SOURCES}, "separately qualified exact HIA library")
        native = NativePersistentRuntime(args.build / build["library"], build["library_sha256"])
        report.update(globals()[args.phase.replace("-", "_")](args, native))
        report.update(status="PASS", native_ns=native.native_ns, library_sha256=native.library_sha256,
                      owner_source_manifest_sha256=sha(args.evidence / "OWNER_SOURCE_MANIFEST.json"),
                      scope="research SQLite owner only; no Rust owner, learned policy or RSI claim")
        shutil.copyfile(args.evidence / "owner.sqlite", args.evidence / ("owner.after_" + args.phase + ".sqlite"))
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report.update(wall_ns=time.perf_counter_ns() - started, process_cpu_ns=time.process_time_ns() - cpu)
        write(args.evidence / (args.phase + ".json"), report)
        print(json.dumps({key: report[key] for key in ("phase", "status", "native_calls", "error") if key in report}))


if __name__ == "__main__":
    main()
