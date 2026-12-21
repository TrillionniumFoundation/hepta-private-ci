"""Four separate real-owner processes; pending-kill deliberately exits with 79.

No native substitution, training, scientific data regeneration or accepting
readback callback. Large outputs belong in a fresh execution directory.
"""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import time
import traceback

from fair_inputs import load_trials
from pair_fixture import (BUDGET, HERE, LIBRARY_SHA, TOTAL_WORK, binding, component,
                          create_population, decoded_pair, inspect_state, load_native,
                          partition, payload, read, require, sha, source_manifest, validate_source_freeze, write)
from scripts.hepta_cells.component_types import PendingExecution, RequestConflict, _bounded_json
from scripts.hepta_cells.lifecycle import CellOwner
from scripts.hepta_cells.native_persistent_pair import NativePersistentPairComponent, pair_digest


def accepted(receipt):
    require(receipt["status"] == "committed" and receipt["state_applied"]
            and receipt["output"]["accepted"], "complete original owner settlement")


def check_pair(state, expected, present):
    decoded = decoded_pair(state)
    require([decoded[slot]["values_q24"][0] for slot in ("first", "latest")] == expected
            and [bool(decoded[slot]["present"]) for slot in ("first", "latest")] == [present, present],
            "native retained pair differs from direct event-index oracle")
    return decoded


def record_step(owner, native, database, part, model, request_id, command):
    before, started = native.calls, time.perf_counter_ns()
    receipt = owner.step(part, model, request_id, command)
    roundtrip = time.perf_counter_ns() - started
    inspected = time.perf_counter_ns()
    retained = inspect_state(database, part)
    inspection = time.perf_counter_ns() - inspected
    require(hashlib.sha256(_bounded_json(retained["state"]).encode()).hexdigest() == receipt["state_digest"],
            "actual SQLite pair matches the original receipt state digest")
    return dict(request_id=request_id, payload=command, receipt=receipt, retained=retained,
                native_calls=native.calls - before, owner_roundtrip_ns=roundtrip,
                owner_framework_ns=roundtrip - receipt["elapsed_ns"], inspection_ns=inspection,
                output_json_bytes=len(_bounded_json(receipt["output"]).encode()),
                receipt_json_bytes=len(_bounded_json(receipt, 524288).encode()))


def live(args, native):
    database = args.evidence / "owner.sqlite"
    owner = create_population(CellOwner, database, native)
    part, model = partition(), component(native)
    try:
        first = record_step(owner, native, database, part, model, "main:first",
                            payload(model.initial_state(), write_cue=True, value_q24=3 << 24))
        accepted(first["receipt"])
        retained_first = owner.checkpoint(part)
        write(args.evidence / "FIRST_CHECKPOINT.json", retained_first)
        second = record_step(owner, native, database, part, model, "main:latest",
                             payload(first["retained"]["state"], write_cue=True, value_q24=-(2 << 24)))
        accepted(second["receipt"])
        check_pair(second["retained"]["state"], [3 << 24, -(2 << 24)], True)
        calls = native.calls
        require(owner.step(part, model, first["request_id"], first["payload"]) == first["receipt"]
                and native.calls == calls, "live historical replay costs zero native calls")
        try:
            owner.step(part, model, first["request_id"], dict(first["payload"], value_q24=1))
        except RequestConflict:
            pass
        else:
            raise AssertionError("changed same-request payload was admitted")
        refusals = []
        for name, changes, reason in (
            ("stale-owner", dict(owner_epoch=1), "stale_owner_epoch"),
            ("stale-pair", dict(source_pair_digest=pair_digest(model.initial_state())), "stale_pair"),
            ("invalid-write-type", dict(write=1), "invalid_macro_frame"),
        ):
            item = record_step(owner, native, database, part, model, name,
                               dict(payload(second["retained"]["state"]), **changes))
            require(not item["receipt"]["output"]["accepted"] and item["receipt"]["output"]["reason"] == reason
                    and item["native_calls"] == 0 and item["retained"]["state"] == second["retained"]["state"],
                    "preflight rejection retained the entire pair without native calls")
            refusals.append(item)

        records = args.evidence / "records"
        records.mkdir()
        trials, science_calls, science_costs = [], 0, Counter()
        for trial in args.trials:
            run = trial["run"]
            trial_part, trial_model = partition(run), component(native, run)
            state = owner.create(trial_part, trial_model, budget=BUDGET, total_work_units=TOTAL_WORK)["state"]
            costs, counts = Counter(), Counter()
            stream = None
            try:
                for row in trial["rows"]:
                    if row["event"] % 64 == 0:
                        if stream:
                            stream.close()
                        stream = (records / (run.replace(":", "_") + f".part{row['event'] // 64}.jsonl")).open("x")
                    command = payload(state, global_reset=row["global_reset"], write_cue=row["write"],
                                      value_q24=row["value_q24"], read_first=row["capture"], read_latest=row["capture"])
                    item = record_step(owner, native, database, trial_part, trial_model, f"event:{row['event']:03d}", command)
                    accepted(item["receipt"])
                    state = item["retained"]["state"]
                    decoded = check_pair(state, row["expected_q24"], row["expected_present"])
                    output = item["receipt"]["output"]
                    expected_calls = 2 * row["global_reset"] + row["first_new_write"] + 2 * row["write"] + 2 * row["capture"]
                    require(item["native_calls"] == output["costs"]["native_calls"] == expected_calls,
                            "every planned RESET/WRITE/READ was actually called")
                    for index, slot in enumerate(("first", "latest")):
                        expected_read = dict(valid=row["expected_present"], memory_epoch=decoded[slot]["memory_epoch"],
                                             value_q24=row["expected_q24"][index]) if row["capture"] else None
                        require(output["readouts"][slot] == expected_read, "native readout only at declared captures")
                    require(output["pair_digest"] == pair_digest(state), "ordered retained pair digest")
                    counts.update({"global_resets": int(row["global_reset"]), "first_writes": int(row["first_new_write"]),
                                   "writes": int(row["write"]), "capture_events": int(row["capture"]),
                                   "macro_events": 1, "native_calls": item["native_calls"]})
                    for operation in output["operations"]:
                        counts[operation["slot"] + ":" + operation["stage"]] += 1
                    for key in ("owner_roundtrip_ns", "owner_framework_ns", "inspection_ns", "output_json_bytes", "receipt_json_bytes"):
                        costs[key] += item[key]
                    costs["component_invocation_ns"] += item["receipt"]["elapsed_ns"]
                    costs["native_ns"] += output["costs"]["native_ns"]
                    costs["work_units"] += item["receipt"]["work_units"]
                    encoded = json.dumps(dict(seed=trial["seed"], family=trial["family"], oracle=row, **item), sort_keys=True)
                    stream.write(encoded + "\n")
                counts["expected_native_calls"] = 2 * counts["global_resets"] + counts["first_writes"] + 2 * counts["writes"] + 2 * counts["capture_events"]
                require(counts["native_calls"] == counts["expected_native_calls"] and counts["macro_events"] == 128,
                        "complete per-trial command ledger")
                checkpoint = owner.checkpoint(trial_part)
                trials.append(dict(seed=trial["seed"], family=trial["family"], run=run, counts=dict(counts), costs=dict(costs),
                                   final_checkpoint=checkpoint, last_payload=item["payload"], last_receipt=item["receipt"]))
                science_calls += counts["native_calls"]
                science_costs.update(costs)
            finally:
                if stream:
                    stream.close()

        pending_part, pending_model = partition("pending"), component(native, "pending")
        state = owner.create(pending_part, pending_model, budget=BUDGET, total_work_units=TOTAL_WORK)["state"]
        pending_baseline = []
        for index, cue in enumerate((1 << 24, -(1 << 24))):
            item = record_step(owner, native, database, pending_part, pending_model, f"baseline:{index}",
                               payload(state, write_cue=True, value_q24=cue))
            accepted(item["receipt"])
            state = item["retained"]["state"]
            pending_baseline.append(item)
        check_pair(state, [1 << 24, -(1 << 24)], True)
        pending_checkpoint = owner.checkpoint(pending_part)
        require(native.calls == science_calls + 18, "science and two lifecycle baselines native ledger")
        return dict(binding=binding(part, model), first=first, latest=second, refusals=refusals,
                    main_checkpoint=owner.checkpoint(part), trials=trials, science_macro_events=4096,
                    science_native_calls=science_calls, science_costs=dict(science_costs),
                    pending_baseline=pending_baseline, pending_checkpoint=pending_checkpoint, native_calls=native.calls)
    finally:
        owner.close()


def cold(args, native):
    prior, database = read(args.evidence / "live.json"), args.evidence / "owner.sqlite"
    owner, part, model = CellOwner(database), partition(), component(native)
    try:
        require(owner.checkpoint(part) == prior["main_checkpoint"], "cold main checkpoint unchanged")
        first = prior["first"]
        require(owner.step(part, model, first["request_id"], first["payload"]) == first["receipt"], "historical main receipt")
        for trial in prior["trials"]:
            replay = owner.step(partition(trial["run"]), component(native, trial["run"]), "event:127", trial["last_payload"])
            require(replay == trial["last_receipt"], "cold original scientific macro replay")
        require(native.calls == 0, "all 33 cold replays caused zero native calls")
        readout = record_step(owner, native, database, part, model, "cold:read", payload(prior["main_checkpoint"]["state"]))
        accepted(readout["receipt"])
        check_pair(readout["retained"]["state"], [3 << 24, -(2 << 24)], True)
        checkpoint = read(args.evidence / "FIRST_CHECKPOINT.json")
        restored = owner.restore(part, model, checkpoint["digest"], model.identity.digest)
        require(restored["epoch"] == 1 and restored["state"] == checkpoint["state"], "actual retained pair restored under a new owner epoch")
        stale = record_step(owner, native, database, part, model, "cold:old-epoch", payload(restored["state"], owner_epoch=0))
        require(stale["receipt"]["output"]["reason"] == "stale_owner_epoch" and stale["native_calls"] == 0
                and stale["retained"]["state"] == restored["state"], "cross-restore stale owner epoch rejected")
        restored_read = record_step(owner, native, database, part, model, "cold:restored-read", payload(restored["state"], owner_epoch=1))
        accepted(restored_read["receipt"])
        check_pair(restored_read["retained"]["state"], [3 << 24, 3 << 24], True)
        calls = native.calls
        require(owner.step(part, model, "cold:restored-read", restored_read["payload"]) == restored_read["receipt"]
                and native.calls == calls == 4, "new-epoch receipt replay adds zero calls")
        require(owner.step(part, model, first["request_id"], first["payload"]) == first["receipt"]
                and native.calls == 4, "historical pre-restore receipt remains replayable without executing")
        return dict(replayed_original_receipts=33, readout=readout, restored=restored, stale=stale,
                    restored_read=restored_read, post_restore_historical_replay=True,
                    native_calls=native.calls, checkpoint=owner.checkpoint(part))
    finally:
        owner.close()


def pending_kill(args, native):
    database = args.evidence / "owner.sqlite"
    owner, part, model = CellOwner(database), partition("pending"), component(native, "pending")
    saved = owner.checkpoint(part)
    before_status = owner.status(part)
    request = payload(saved["state"], global_reset=True, write_cue=True, value_q24=7 << 24)
    write(args.evidence / "PENDING_INPUT.json", dict(checkpoint=saved, payload=request, request_id="pending:macro", owner_status=before_status))
    original = NativePersistentPairComponent._native_proposal
    trace = []

    def crash_after_latest_reset(self, step, source):
        status, output = original(self, step, source)
        trace.append(dict(slot=step.slot, operation=step.operation, stage=step.stage,
                          source_checkpoint_hex=source.hex(), command_hex=step.workspace.hex(),
                          native_status=status, output_hex=output.hex()))
        if step.slot == "latest" and step.stage == "latest-reset":
            require(native.calls == 4 and status == 88, "actual fourth native call before latest WRITE")
            retained = inspect_state(database, part)
            require(retained["state"] == saved["state"], "all four native proposals remain uncommitted")
            target = args.evidence / "PENDING_NATIVE_RETURN.json"
            with target.open("x") as stream:
                json.dump(dict(native_calls=native.calls, proposals=trace, retained=retained,
                               pid=os.getpid(), injection="os._exit(79) after real latest RESET, before latest WRITE"), stream, sort_keys=True)
                stream.flush()
                os.fsync(stream.fileno())
            os._exit(79)
        return status, output

    NativePersistentPairComponent._native_proposal = crash_after_latest_reset
    owner.step(part, model, "pending:macro", request)
    raise AssertionError("explicit process exit was not reached")


def pending_cold(args, native):
    saved, actual = read(args.evidence / "PENDING_INPUT.json"), read(args.evidence / "PENDING_NATIVE_RETURN.json")
    require(actual["native_calls"] == 4 and len(actual["proposals"]) == 4, "real interrupted macro retained its four observed native returns")
    database = args.evidence / "owner.sqlite"
    owner, part, model = CellOwner(database), partition("pending"), component(native, "pending")
    rejected = []
    try:
        for name, action in (
            ("same-request", lambda: owner.step(part, model, "pending:macro", saved["payload"])),
            ("new-request", lambda: owner.step(part, model, "pending:other", saved["payload"])),
            ("checkpoint", lambda: owner.checkpoint(part)),
            ("unknown-readback", lambda: owner.reconcile(part, model, "pending:macro", lambda _: None)),
        ):
            try:
                action()
            except PendingExecution:
                rejected.append(name)
            else:
                raise AssertionError("uncertain pair macro was replayed or treated as settled")
        status, retained = owner.status(part), inspect_state(database, part)
        require(retained["state"] == saved["checkpoint"]["state"]
                and status["pending"] == ["pending:macro"] and native.calls == 0
                and status["sequence"] == saved["owner_status"]["sequence"]
                and status["remaining_work_units"] == saved["owner_status"]["remaining_work_units"] - BUDGET.max_work_units,
                "old pair and full pending reservation survived independent-process recovery")
        return dict(rejected=rejected, owner_status=status, retained=retained, native_calls=native.calls,
                    original_pair_retained=True, native_returns_not_used_as_readback=True,
                    attempts=owner.attempts(part, "pending:macro"))
    finally:
        owner.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("live", "cold", "pending-kill", "pending-cold"), required=True)
    for name in ("build", "numeric-evidence", "evidence", "fair-inputs", "fair-pin"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected-fair-pin-sha256", required=True)
    args = parser.parse_args()
    require(args.fair_inputs.resolve() not in args.evidence.resolve().parents
            and args.evidence.resolve() != args.fair_inputs.resolve(), "execution evidence must not change original scientific inputs")
    if args.phase == "live":
        args.evidence.mkdir(parents=True, exist_ok=False)
    report_path = args.evidence / (args.phase + ".json")
    require(args.evidence.is_dir() and not report_path.exists(), "fresh phase output")
    report = dict(schema="hepta.persistent-pair.owner-qualification.v1", status="FAIL", phase=args.phase, pid=os.getpid())
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    try:
        validate_source_freeze()
        manifest = source_manifest()
        require(sha(args.fair_pin) == args.expected_fair_pin_sha256, "explicit frozen fair input pin")
        pin = read(args.fair_pin)
        args.trials = load_trials(args.fair_inputs, pin)
        if args.phase == "live":
            write(args.evidence / "SOURCE_MANIFEST.json", manifest)
            shutil.copyfile(HERE / "SOURCE_FREEZE.json", args.evidence / "SOURCE_FREEZE_USED.json")
            shutil.copyfile(args.fair_pin, args.evidence / "FAIR_INPUT_PIN.json")
            shutil.copyfile(args.build / "BUILD_RESULT.json", args.evidence / "NUMERIC_BUILD_RESULT.json")
            shutil.copyfile(args.numeric_evidence / "QUALIFICATION.json", args.evidence / "NUMERIC_QUALIFICATION.json")
        else:
            require(manifest == read(args.evidence / "SOURCE_MANIFEST.json")
                    and sha(HERE / "SOURCE_FREEZE.json") == sha(args.evidence / "SOURCE_FREEZE_USED.json")
                    and sha(args.evidence / "FAIR_INPUT_PIN.json") == args.expected_fair_pin_sha256, "unchanged source and input snapshot")
        native = load_native(args.build, args.numeric_evidence)
        report.update(globals()[args.phase.replace("-", "_")](args, native))
        require(source_manifest() == manifest, "source snapshot unchanged through the phase")
        load_trials(args.fair_inputs, pin)
        report.update(status="PASS", native_ns=native.native_ns, library_sha256=LIBRARY_SHA,
                      source_manifest_sha256=sha(args.evidence / "SOURCE_MANIFEST.json"),
                      source_freeze_sha256=sha(args.evidence / "SOURCE_FREEZE_USED.json"),
                      fair_input_pin_sha256=args.expected_fair_pin_sha256,
                      scope="two kernel instances, one research SQLite owner; no distributed owner atomicity, Rust integration, learned gates or RSI")
        shutil.copyfile(args.evidence / "owner.sqlite", args.evidence / ("owner.after_" + args.phase + ".sqlite"))
        report["sqlite_main_file_bytes_after_close"] = (args.evidence / "owner.sqlite").stat().st_size
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report.update(wall_ns=time.perf_counter_ns() - started, process_cpu_ns=time.process_time_ns() - cpu,
                      process_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024),
                      rss_scope="whole qualification process including evidence arrays, Python, SQLite and library; not component-only")
        write(report_path, report)
        print(json.dumps({key: report[key] for key in ("phase", "status", "native_calls", "error") if key in report}))


if __name__ == "__main__":
    main()
