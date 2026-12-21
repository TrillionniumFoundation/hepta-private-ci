"""Small four-process lifecycle qualification; no original numeric-suite rerun."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import time
import traceback

from owner_fixture import (BUDGET, HERE, LIBRARY_SHA256, MAIN_VALUES, PENDING_VALUES,
                           TOTAL_WORK, binding, component, create_population,
                           inspect_state, load_native, partition, payload, read,
                           require, sha, source_manifest, validate_source_freeze, write)
from scripts.hepta_cells.component_types import PendingExecution, RequestConflict, _bounded_json
from scripts.hepta_cells.lifecycle import CellOwner
from scripts.hepta_cells.native_ring_delay import NativeRingDelayComponent, state_digest


def record_step(owner, native, database, part, model, request_id, command):
    before, started = native.calls, time.perf_counter_ns()
    receipt = owner.step(part, model, request_id, command)
    roundtrip = time.perf_counter_ns() - started
    inspected = time.perf_counter_ns()
    retained = inspect_state(database, part)
    inspection = time.perf_counter_ns() - inspected
    require(hashlib.sha256(_bounded_json(retained["state"]).encode()).hexdigest() == receipt["state_digest"],
            "original DB state matches its committed receipt")
    return dict(request_id=request_id, payload=command, receipt=receipt, retained=retained,
                native_calls=native.calls - before, owner_roundtrip_ns=roundtrip,
                owner_framework_ns=roundtrip - receipt["elapsed_ns"], inspection_ns=inspection,
                input_json_bytes=len(_bounded_json(command).encode()),
                state_json_bytes=len(_bounded_json(retained["state"]).encode()),
                output_json_bytes=len(_bounded_json(receipt["output"]).encode()),
                receipt_json_bytes=len(_bounded_json(receipt, 524288).encode()))


def accepted(item, readout):
    receipt = item["receipt"]
    require(receipt["status"] == "committed" and receipt["state_applied"]
            and receipt["output"]["accepted"] and receipt["output"]["readout"] == readout,
            "whole owner commit and exact declared native readout")


def expected_read(valid, value=0, epoch=1):
    return dict(valid=valid, memory_epoch=epoch, lag=4, value_q24=value)


def live(args, native):
    database = args.evidence / "owner.sqlite"
    owner, part, model = create_population(CellOwner, database, native), partition(), component(native)
    try:
        state, main = model.initial_state(), []
        for index, cue in enumerate(MAIN_VALUES):
            item = record_step(owner, native, database, part, model, f"main:push:{index}", payload(state, value_q24=cue))
            accepted(item, expected_read(index >= 4, MAIN_VALUES[index - 4] if index >= 4 else 0))
            state = item["retained"]["state"]
            main.append(item)
            if index == 4:
                write(args.evidence / "RESTORE_CHECKPOINT.json", owner.checkpoint(part))
        reset = record_step(owner, native, database, part, model, "main:reset", payload(state, operation="reset"))
        accepted(reset, None)
        main.append(reset)
        after = record_step(owner, native, database, part, model, "main:after-reset",
                            payload(reset["retained"]["state"], value_q24=7 << 24))
        accepted(after, expected_read(False, epoch=2))
        main.append(after)
        state = after["retained"]["state"]
        calls = native.calls
        require(owner.step(part, model, main[0]["request_id"], main[0]["payload"]) == main[0]["receipt"]
                and native.calls == calls == 15, "historical live request costs zero native calls")
        try:
            owner.step(part, model, main[0]["request_id"], dict(main[0]["payload"], value_q24=1))
        except RequestConflict:
            pass
        else:
            raise AssertionError("same-request payload conflict was admitted")
        refusals = []
        for name, changes, reason in (
            ("old-owner", dict(owner_epoch=1), "stale_owner_epoch"),
            ("old-state", dict(source_state_digest=state_digest(model.initial_state())), "stale_state"),
            ("boolean-value", dict(value_q24=True), "invalid_macro_frame"),
        ):
            item = record_step(owner, native, database, part, model, name, dict(payload(state), **changes))
            require(item["receipt"]["output"]["reason"] == reason and not item["receipt"]["output"]["accepted"]
                    and item["native_calls"] == 0 and item["retained"]["state"] == state, "preflight zero-call refusal")
            refusals.append(item)
        pending_part, pending_model = partition("pending"), component(native, "pending")
        state = owner.create(pending_part, pending_model, budget=BUDGET, total_work_units=TOTAL_WORK)["state"]
        pending = []
        for index, cue in enumerate(PENDING_VALUES):
            item = record_step(owner, native, database, pending_part, pending_model, f"baseline:{index}", payload(state, value_q24=cue))
            accepted(item, expected_read(index >= 4, PENDING_VALUES[0] if index >= 4 else 0))
            state = item["retained"]["state"]
            pending.append(item)
        require(native.calls == 25, "fixed live native call ledger")
        return dict(binding=binding(part, model), main=main, refusals=refusals,
                    main_checkpoint=owner.checkpoint(part), pending_baseline=pending,
                    pending_checkpoint=owner.checkpoint(pending_part), native_calls=native.calls)
    finally:
        owner.close()


def cold(args, native):
    prior, database = read(args.evidence / "live.json"), args.evidence / "owner.sqlite"
    owner, part, model = CellOwner(database), partition(), component(native)
    try:
        require(owner.checkpoint(part) == prior["main_checkpoint"], "original checkpoint recovered in a new process")
        for item in (prior["main"][0], prior["main"][-1]):
            require(owner.step(part, model, item["request_id"], item["payload"]) == item["receipt"], "original main receipt")
        item = prior["pending_baseline"][-1]
        require(owner.step(partition("pending"), component(native, "pending"), item["request_id"], item["payload"]) == item["receipt"]
                and native.calls == 0, "three cold original receipts cost zero native calls")
        follow = record_step(owner, native, database, part, model, "cold:push",
                             payload(prior["main_checkpoint"]["state"], value_q24=8 << 24))
        accepted(follow, expected_read(False, epoch=2))
        saved = read(args.evidence / "RESTORE_CHECKPOINT.json")
        restored = owner.restore(part, model, saved["digest"], model.identity.digest)
        require(restored["epoch"] == 1 and restored["state"] == saved["state"], "real old checkpoint restored under new owner epoch")
        stale = record_step(owner, native, database, part, model, "cold:stale-owner", payload(restored["state"], owner_epoch=0))
        require(stale["receipt"]["output"]["reason"] == "stale_owner_epoch" and stale["native_calls"] == 0
                and stale["retained"]["state"] == restored["state"], "old owner epoch after restoration")
        continued = record_step(owner, native, database, part, model, "cold:restored-push",
                                payload(restored["state"], owner_epoch=1, value_q24=6 << 24))
        accepted(continued, expected_read(True, 1 << 24))
        require(owner.step(part, model, continued["request_id"], continued["payload"]) == continued["receipt"], "new-epoch receipt replay")
        first = prior["main"][0]
        require(owner.step(part, model, first["request_id"], first["payload"]) == first["receipt"] and native.calls == 4,
                "historical receipt remains replayable after restore without new native calls")
        return dict(replayed_original_receipts=3, follow=follow, restored=restored, stale=stale,
                    continued=continued, post_restore_historical_replay=True,
                    native_calls=native.calls, checkpoint=owner.checkpoint(part))
    finally:
        owner.close()


def pending_kill(args, native):
    database = args.evidence / "owner.sqlite"
    owner, part, model = CellOwner(database), partition("pending"), component(native, "pending")
    saved, status = owner.checkpoint(part), owner.status(part)
    request = payload(saved["state"], value_q24=6 << 24)
    write(args.evidence / "PENDING_INPUT.json", dict(checkpoint=saved, owner_status=status, payload=request, request_id="pending:macro"))
    original = NativeRingDelayComponent._native_proposal

    def crash_after_actual_push(self, step, source):
        native_status, output = original(self, step, source)
        require(step.operation == "push" and native.calls == 1 and native_status == 104, "actual PUSH before absent READ")
        retained = inspect_state(database, part)
        require(retained["state"] == saved["state"], "PUSH proposal has not partially committed")
        with (args.evidence / "PENDING_NATIVE_RETURN.json").open("x") as stream:
            json.dump(dict(pid=os.getpid(), native_calls=native.calls, native_ns=native.native_ns,
                           proposal=dict(operation=step.operation, source_checkpoint_hex=source.hex(),
                                         command_hex=step.workspace.hex(), native_status=native_status, output_hex=output.hex()),
                           retained=retained, injection="os._exit(79) after actual PUSH, before READ"), stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os._exit(79)

    NativeRingDelayComponent._native_proposal = crash_after_actual_push
    owner.step(part, model, "pending:macro", request)
    raise AssertionError("explicit process exit was not reached")


def pending_cold(args, native):
    saved = read(args.evidence / "PENDING_INPUT.json")
    database = args.evidence / "owner.sqlite"
    owner, part, model = CellOwner(database), partition("pending"), component(native, "pending")
    rejected = []
    try:
        for name, action in (
            ("same-request", lambda: owner.step(part, model, "pending:macro", saved["payload"])),
            ("new-request", lambda: owner.step(part, model, "pending:new", saved["payload"])),
            ("checkpoint", lambda: owner.checkpoint(part)),
            ("unknown-readback", lambda: owner.reconcile(part, model, "pending:macro", lambda _: None)),
        ):
            try:
                action()
            except PendingExecution:
                rejected.append(name)
            else:
                raise AssertionError("incomplete ring macro was executed or treated as committed")
        status, retained = owner.status(part), inspect_state(database, part)
        require(retained["state"] == saved["checkpoint"]["state"] and status["pending"] == ["pending:macro"]
                and native.calls == 0 and status["sequence"] == saved["owner_status"]["sequence"]
                and status["remaining_work_units"] == saved["owner_status"]["remaining_work_units"] - 16,
                "original state and complete pending reservation survived cold recovery")
        return dict(rejected=rejected, owner_status=status, retained=retained, native_calls=native.calls,
                    unavailable_readback=True)
    finally:
        owner.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("live", "cold", "pending-kill", "pending-cold"), required=True)
    for name in ("build", "numeric-evidence", "evidence"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected-source-freeze-sha256", required=True)
    args = parser.parse_args()
    require(HERE.resolve() not in args.evidence.resolve().parents and args.evidence.resolve() != HERE.resolve(), "new evidence outside frozen sources")
    if args.phase == "live":
        args.evidence.mkdir(parents=True, exist_ok=False)
    report_path = args.evidence / (args.phase + ".json")
    require(args.evidence.is_dir() and not report_path.exists(), "fresh phase report")
    report = dict(schema="hepta.ring-delay.owner-qualification.v1", status="FAIL", phase=args.phase, pid=os.getpid())
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    try:
        validate_source_freeze()
        require(sha(HERE / "SOURCE_FREEZE.json") == args.expected_source_freeze_sha256, "explicit reviewed source pin")
        manifest = source_manifest()
        if args.phase == "live":
            write(args.evidence / "SOURCE_MANIFEST.json", manifest)
            shutil.copyfile(HERE / "SOURCE_FREEZE.json", args.evidence / "SOURCE_FREEZE_USED.json")
            shutil.copyfile(args.build / "BUILD_RESULT.json", args.evidence / "NUMERIC_BUILD_RESULT.json")
            shutil.copyfile(args.numeric_evidence / "QUALIFICATION.json", args.evidence / "NUMERIC_QUALIFICATION.json")
        else:
            require(manifest == read(args.evidence / "SOURCE_MANIFEST.json")
                    and sha(args.evidence / "SOURCE_FREEZE_USED.json") == args.expected_source_freeze_sha256, "same frozen source in every process")
        native = load_native(args.build, args.numeric_evidence)
        report.update(globals()[args.phase.replace("-", "_")](args, native))
        require(source_manifest() == manifest, "source snapshot unchanged through phase")
        report.update(status="PASS", native_ns=native.native_ns, library_sha256=LIBRARY_SHA256,
                      source_manifest_sha256=sha(args.evidence / "SOURCE_MANIFEST.json"),
                      source_freeze_sha256=args.expected_source_freeze_sha256,
                      scope="small real research-owner lifecycle qualification; no numeric-suite rerun, task training, Rust owner or RSI")
        shutil.copyfile(args.evidence / "owner.sqlite", args.evidence / ("owner.after_" + args.phase + ".sqlite"))
        report["sqlite_main_file_bytes_after_close"] = (args.evidence / "owner.sqlite").stat().st_size
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report.update(wall_ns=time.perf_counter_ns() - started, process_cpu_ns=time.process_time_ns() - cpu,
                      process_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024),
                      rss_scope="whole process including Python, other imported components, SQLite, library and evidence")
        write(report_path, report)
        print(json.dumps({key: report[key] for key in ("phase", "status", "native_calls", "error") if key in report}))


if __name__ == "__main__":
    main()
