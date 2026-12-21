"""Read-only evidence checker; no CellOwner construction, native load or fitting.

Replays integer specifications, not native/owner execution. It checks every
scientific macro against retained raw inputs and the actual SQLite receipts.
"""

import argparse
from contextlib import closing
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3
import struct

from fair_inputs import load_trials
from pair_fixture import HERE, LIBRARY_SHA, partition, read, require, sha, source_manifest, validate_source_freeze, write

spec = importlib.util.spec_from_file_location("original_integer_specification", HERE.parent / "persistent_memory/reference.py")
oracle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(oracle)
SLOTS = ("first", "latest")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def pair_digest(state):
    return digest(["hepta.cell.ordered-persistent-pair.v1", state])


def expected_macro(state, command):
    require(command["source_pair_digest"] == pair_digest(state)
            and command["macro_sequence"] > state["macro_sequence"], "original ordered source and macro sequence")
    raw = {slot: bytes.fromhex(state[slot + "_checkpoint_hex"]) for slot in SLOTS}
    schedule = []
    if command["global_reset"]:
        schedule += [(slot, oracle.RESET, "global-reset") for slot in SLOTS]
    if command["write"]:
        if command["global_reset"] or not oracle.decode(raw["first"])["present"]:
            schedule.append(("first", oracle.WRITE, "first-write"))
        schedule += [("latest", oracle.RESET, "latest-reset"), ("latest", oracle.WRITE, "latest-write")]
    schedule += [(slot, oracle.READ, "read") for slot in SLOTS if command["read_" + slot]]
    operations, proposals, readouts = [], [], {slot: None for slot in SLOTS}
    for slot, operation, stage in schedule:
        source = raw[slot]
        decoded = oracle.decode(source)
        workspace = oracle.command(source, operation, decoded["revision"] + 1,
                                   values=[command["value_q24"]] if operation == oracle.WRITE else [0])
        status, output = oracle.transition(source, b"\x6d" * 88, workspace)
        require(status == 88, "independent integer specification accepted the full admitted macro")
        raw[slot] = oracle.next_checkpoint(output)
        name = {oracle.RESET: "reset", oracle.WRITE: "write", oracle.READ: "read"}[operation]
        operations.append(dict(slot=slot, operation=name, stage=stage,
                               source_checkpoint_sha256=hashlib.sha256(source).hexdigest(),
                               checkpoint_sha256=hashlib.sha256(raw[slot]).hexdigest(), native_status=88))
        proposals.append(dict(slot=slot, operation=name, stage=stage, source_checkpoint_hex=source.hex(),
                              command_hex=workspace.hex(), native_status=status, output_hex=output.hex()))
        if operation == oracle.READ:
            valid, epoch = struct.unpack_from("<QQ", output)
            readouts[slot] = dict(valid=bool(valid), memory_epoch=epoch, value_q24=struct.unpack_from("<i", output, 84)[0])
    target = dict(state, macro_revision=state["macro_revision"] + 1, macro_sequence=command["macro_sequence"],
                  **{slot + "_checkpoint_hex": raw[slot].hex() for slot in SLOTS})
    return target, operations, readouts, proposals


def committed_record(db, part, item, source, *, refused=False):
    row = db.execute("SELECT payload,receipt,status FROM intents WHERE partition=? AND request=?", (part.digest, item["request_id"])).fetchone()
    require(row is not None and row[2] == "committed" and json.loads(row[0]) == item["payload"]
            and json.loads(row[1]) == item["receipt"], "evidence is the actual retained owner intent/receipt")
    receipt, output = item["receipt"], item["receipt"]["output"]
    require(receipt["status"] == "committed" and receipt["state_applied"]
            and receipt["partition_digest"] == part.digest
            and receipt["identity_digest"] == source["identity"], "complete owner commit, identity and partition")
    if refused:
        require(output["accepted"] is False and item["native_calls"] == output["native_calls"] == 0
                and receipt["work_units"] == 1, "known refusal has zero native calls")
        target, count = source, 0
    else:
        target, operations, readouts, _ = expected_macro(source, item["payload"])
        count = len(operations)
        require(output["accepted"] is True and output["operations"] == operations and output["readouts"] == readouts
                and output["source_pair_digest"] == pair_digest(source) and output["pair_digest"] == pair_digest(target)
                and output["macro_revision"] == target["macro_revision"] and output["macro_sequence"] == target["macro_sequence"]
                and item["native_calls"] == output["costs"]["native_calls"] == count
                and receipt["work_units"] == output["costs"]["work_units"] == 1 + 2 * count,
                "actual HIA/owner result equals the separate integer specification")
        require(receipt["epoch"] == item["payload"]["owner_epoch"] == output["owner_epoch"]
                and output["costs"]["input_json_bytes"] == len(canonical(item["payload"]))
                and output["costs"]["state_json_bytes"] == len(canonical(target))
                and output["costs"]["planned_command_bytes"] == 68 * count
                and output["costs"]["max_active_ctypes_buffer_bytes"] == (323 if count else 0),
                "admitted owner epoch and scoped serialized/native buffer accounting")
    require(item["retained"]["state"] == target and receipt["state_digest"] == digest(target)
            and item["owner_framework_ns"] == item["owner_roundtrip_ns"] - receipt["elapsed_ns"] >= 0,
            "whole retained pair and measured owner overhead")
    require(item["output_json_bytes"] == len(canonical(output)) and item["receipt_json_bytes"] == len(canonical(receipt)),
            "actual serialized payload sizes")
    return target, count


def initial_state(db, part):
    snapshots = [json.loads(row[0]) for row in db.execute("SELECT snapshot FROM checkpoints WHERE partition=?", (part.digest,))]
    matches = [item for item in snapshots if item["epoch"] == item["sequence"] == 0]
    require(len(matches) == 1, "exact original initial checkpoint")
    state = matches[0]["state"]
    require(state["macro_revision"] == state["macro_sequence"] == 0
            and state["execution_binding"]["cell_id"] == part.cell_id
            and state["execution_binding"]["episode_id"] == part.run_id,
            "initial macro and run binding")
    expected = oracle.checkpoint([0], generation=7).hex()
    require(all(state[slot + "_checkpoint_hex"] == expected for slot in SLOTS), "two separate exact initial kernel frames")
    return state


def verify(evidence, fair_inputs):
    validate_source_freeze()
    require(sha(HERE / "SOURCE_FREEZE.json") == sha(evidence / "SOURCE_FREEZE_USED.json"), "exact executed source freeze")
    require(read(evidence / "SOURCE_MANIFEST.json") == source_manifest(), "current frozen source snapshot")
    pin = read(evidence / "FAIR_INPUT_PIN.json")
    trials = load_trials(fair_inputs, pin)
    live, cold, recovered = [read(evidence / (phase + ".json")) for phase in ("live", "cold", "pending-cold")]
    interrupted = read(evidence / "PENDING_NATIVE_RETURN.json")
    for report in (live, cold, recovered):
        require(report["status"] == "PASS" and report["library_sha256"] == LIBRARY_SHA
                and report["source_manifest_sha256"] == sha(evidence / "SOURCE_MANIFEST.json")
                and report["source_freeze_sha256"] == sha(evidence / "SOURCE_FREEZE_USED.json")
                and report["fair_input_pin_sha256"] == sha(evidence / "FAIR_INPUT_PIN.json"), "separate phase source/library/input pins")
    require(len({report["pid"] for report in (live, cold, recovered, interrupted)}) == 4, "four distinct actual process identities")
    exits = read(evidence / "PHASE_EXITS.json")
    require(exits["status"] == "PASS" and [(row["phase"], row["exit_code"]) for row in exits["phases"]]
            == [("live", 0), ("cold", 0), ("pending-kill", 79), ("pending-cold", 0)], "recorded four actual process exits")
    database = evidence / "owner.after_pending-cold.sqlite"
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "retained SQLite structural integrity")
        events, science_calls = 0, 0
        for trial in trials:
            part = partition(trial["run"])
            state = initial_state(db, part)
            records = []
            for chunk in range(2):
                name = trial["run"].replace(":", "_") + f".part{chunk}.jsonl"
                records.extend(json.loads(line) for line in (evidence / "records" / name).read_text().splitlines())
            require(len(records) == 128, "complete 128-event record")
            for item, expected in zip(records, trial["rows"], strict=True):
                require(item["oracle"] == expected and item["seed"] == trial["seed"] and item["family"] == trial["family"],
                        "actual event provenance and direct retained-raw input oracle")
                command = item["payload"]
                require((command["global_reset"], command["write"], command["value_q24"], command["read_first"], command["read_latest"], command["owner_epoch"])
                        == (expected["global_reset"], expected["write"], expected["value_q24"], expected["capture"], expected["capture"], 0),
                        "no gate/value/capture substitutions")
                state, count = committed_record(db, part, item, state)
                require(count == 2 * expected["global_reset"] + expected["first_new_write"] + 2 * expected["write"] + 2 * expected["capture"],
                        "independent event command count")
                science_calls += count
                events += 1
            final = json.loads(db.execute("SELECT state FROM cells WHERE partition=?", (part.digest,)).fetchone()[0])
            require(final == state, "cold replay did not alter the scientific pair")

        part = partition()
        main = initial_state(db, part)
        main, _ = committed_record(db, part, live["first"], main)
        first = main
        main, _ = committed_record(db, part, live["latest"], main)
        for item in live["refusals"]:
            main, _ = committed_record(db, part, item, main, refused=True)
        main, _ = committed_record(db, part, cold["readout"], main)
        require(cold["restored"]["state"] == first and cold["restored"]["epoch"] == 1, "actual explicit retained checkpoint restoration")
        main, _ = committed_record(db, part, cold["stale"], first, refused=True)
        require(cold["stale"]["receipt"]["output"]["reason"] == "stale_owner_epoch", "old owner epoch refusal")
        main, _ = committed_record(db, part, cold["restored_read"], main)
        require(json.loads(db.execute("SELECT state FROM cells WHERE partition=?", (part.digest,)).fetchone()[0]) == main,
                "final restored main state is the original owner state")

        part = partition("pending")
        state = initial_state(db, part)
        for item in live["pending_baseline"]:
            state, _ = committed_record(db, part, item, state)
        saved = read(evidence / "PENDING_INPUT.json")
        require(saved["checkpoint"]["state"] == state, "interrupt used the real old nonempty pair")
        _, _, _, proposals = expected_macro(state, saved["payload"])
        require(len(proposals) == 7 and interrupted["proposals"] == proposals[:4]
                and interrupted["retained"]["state"] == state and interrupted["native_calls"] == 4,
                "four real native returns precede the missing latest WRITE/READ suffix")
        pending = db.execute("SELECT status,receipt,reserved,payload FROM intents WHERE partition=? AND request='pending:macro'", (part.digest,)).fetchone()
        row = db.execute("SELECT state,generation,sequence,remaining FROM cells WHERE partition=?", (part.digest,)).fetchone()
        require(pending[:3] == ("pending", None, 16) and json.loads(pending[3]) == saved["payload"]
                and json.loads(row[0]) == state and row[2] == saved["owner_status"]["sequence"]
                and row[3] == saved["owner_status"]["remaining_work_units"] - 16,
                "no partial state commit, no automatic retry, original pending reservation")
        require(recovered["owner_status"]["pending"] == ["pending:macro"] and recovered["native_calls"] == 0
                and recovered["rejected"] == ["same-request", "new-request", "checkpoint", "unknown-readback"], "independent pending recovery refusal paths")
        retained = list(db.execute("SELECT receipt FROM intents WHERE status='committed'"))
        receipts = [json.loads(row[0]) for row in retained]
        calls = sum(item["output"].get("costs", {}).get("native_calls", item["output"].get("native_calls", 0)) for item in receipts)
        work = sum(item["work_units"] for item in receipts)
        accepted_count = sum(item["output"]["accepted"] for item in receipts)
        require(events == 4096 and len(receipts) == 4106 and accepted_count == 4102
                and calls == science_calls + 22 and work == 4150 + 2 * science_calls
                and db.execute("SELECT count(*) FROM intents WHERE status='pending'").fetchone()[0] == 1,
                "full actual owner cost and commit ledger")
    require(live["native_calls"] == science_calls + 18 and cold["native_calls"] == 4 and recovered["native_calls"] == 0
            and cold["post_restore_historical_replay"] is True,
            "all phase native call totals")
    return dict(status="PASS_READ_ONLY", scientific_macro_events=events, scientific_native_calls=science_calls,
                committed_macros=len(receipts), accepted_macros=accepted_count, preflight_refusals=4,
                committed_native_calls=calls, pending_native_calls=4, committed_work_units=work,
                pending_reserved_work_units=16, source_manifest_sha256=sha(evidence / "SOURCE_MANIFEST.json"),
                source_freeze_sha256=sha(evidence / "SOURCE_FREEZE_USED.json"),
                fair_input_pin_sha256=sha(evidence / "FAIR_INPUT_PIN.json"), sqlite_sha256=sha(database),
                scope="pure integer specifications and original saved records; no native/owner replay, scientific fitting or production claim")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--fair-inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(args.output.resolve() not in (args.evidence / "owner.sqlite", args.evidence / "owner.after_pending-cold.sqlite"), "new report only")
    report = verify(args.evidence, args.fair_inputs)
    write(args.output, report)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
