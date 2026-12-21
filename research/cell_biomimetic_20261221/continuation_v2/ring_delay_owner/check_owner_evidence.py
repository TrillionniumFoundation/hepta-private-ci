"""Read only saved ring-owner evidence; never load native or construct owner."""

import argparse
from contextlib import closing
import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3

from owner_fixture import (CAPACITY, GENERATION, HERE, LAG, LIBRARY_SHA256,
                           MAIN_VALUES, NUMERIC, PENDING_VALUES, partition, read,
                           require, sha, source_manifest, validate_source_freeze, write)

spec = importlib.util.spec_from_file_location("original_ring_integer_specification", NUMERIC / "reference.py")
oracle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(oracle)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def state_digest(state):
    return digest(["hepta.cell.ring-delay-completed-macro.v1", state])


def initial_state(db, part):
    snapshots = [json.loads(row[0]) for row in db.execute("SELECT snapshot FROM checkpoints WHERE partition=?", (part.digest,))]
    matches = [item for item in snapshots if item["epoch"] == item["sequence"] == 0]
    require(len(matches) == 1, "one original initial checkpoint")
    state = matches[0]["state"]
    require(state["macro_revision"] == state["macro_sequence"] == 0
            and state["execution_binding"]["cell_id"] == part.cell_id
            and state["execution_binding"]["episode_id"] == part.run_id
            and state["checkpoint_hex"] == oracle.checkpoint([0] * CAPACITY, generation=GENERATION).hex(),
            "original empty ring and stable run binding")
    return state


def expected_macro(state, command):
    require(command["operation"] in ("push_read", "reset")
            and command["source_state_digest"] == state_digest(state)
            and command["macro_sequence"] > state["macro_sequence"], "original source and forward macro sequence")
    operations = (oracle.PUSH, oracle.READ) if command["operation"] == "push_read" else (oracle.RESET,)
    raw, records, proposals, readout = bytes.fromhex(state["checkpoint_hex"]), [], [], None
    for operation in operations:
        source = raw
        decoded = oracle.decode(source)
        workspace = oracle.command(source, operation, decoded["revision"] + 1,
                                   value=command["value_q24"] if operation == oracle.PUSH else 0,
                                   lag=LAG if operation == oracle.READ else 0)
        status, output = oracle.transition(source, b"\x6d" * (84 + 4 * CAPACITY), workspace)
        require(status == 104, "independent integer specification accepted the full admitted macro")
        raw = oracle.next_checkpoint(output)
        name = {oracle.PUSH: "push", oracle.READ: "read", oracle.RESET: "reset"}[operation]
        records.append(dict(operation=name, source_checkpoint_sha256=hashlib.sha256(source).hexdigest(),
                            checkpoint_sha256=hashlib.sha256(raw).hexdigest(), native_status=status))
        proposals.append(dict(operation=name, source_checkpoint_hex=source.hex(), command_hex=workspace.hex(),
                              native_status=status, output_hex=output.hex()))
        if operation == oracle.READ:
            valid, epoch, value = oracle.readout(output)
            readout = dict(valid=bool(valid), memory_epoch=epoch, lag=LAG, value_q24=value)
    target = dict(state, macro_revision=state["macro_revision"] + 1,
                  macro_sequence=command["macro_sequence"], checkpoint_hex=raw.hex())
    return target, records, proposals, readout


def verify_record(db, part, item, source, *, owner_epoch=0, refusal=None):
    row = db.execute("SELECT payload,receipt,status FROM intents WHERE partition=? AND request=?", (part.digest, item["request_id"])).fetchone()
    require(row is not None and row[2] == "committed" and json.loads(row[0]) == item["payload"]
            and json.loads(row[1]) == item["receipt"], "record is the retained original owner intent and receipt")
    receipt, output = item["receipt"], item["receipt"]["output"]
    require(receipt["status"] == "committed" and receipt["state_applied"]
            and receipt["partition_digest"] == part.digest and receipt["identity_digest"] == source["identity"]
            and receipt["epoch"] == output["owner_epoch"] == owner_epoch, "whole owner commit and immutable binding")
    if refusal is not None:
        target = source
        require(output["accepted"] is False and output["reason"] == refusal
                and item["native_calls"] == output["native_calls"] == 0 and receipt["work_units"] == 1
                and output["source_state_digest"] == state_digest(source), "known preflight refusal costs zero native calls")
    else:
        require(item["payload"]["owner_epoch"] == owner_epoch, "accepted caller binds the actual owner epoch")
        target, records, _, readout = expected_macro(source, item["payload"])
        calls, cost = len(records), output["costs"]
        require(output["accepted"] is True and output["operations"] == records and output["readout"] == readout
                and output["source_state_digest"] == state_digest(source) and output["state_digest"] == state_digest(target)
                and output["macro_revision"] == target["macro_revision"] and output["macro_sequence"] == target["macro_sequence"]
                and item["native_calls"] == cost["native_calls"] == calls
                and receipt["work_units"] == cost["work_units"] == 1 + (CAPACITY + 1) * calls,
                "actual HIA frames equal original independent integer specification")
        require(cost["raw_checkpoint_bytes"] == 84 and cost["planned_command_bytes"] == 72 * calls
                and cost["max_active_native_abi_bytes"] == 260 and cost["max_active_ctypes_buffer_bytes"] == 359
                and cost["input_json_bytes"] == item["input_json_bytes"]
                and cost["state_json_bytes"] == item["state_json_bytes"]
                and 0 <= cost["native_ns"] <= cost["component_wall_ns"] <= receipt["elapsed_ns"],
                "capacity-scoped actual byte and timing accounting")
    require(item["retained"]["state"] == target and receipt["state_digest"] == digest(target)
            and item["retained"]["owner_epoch"] == owner_epoch
            and item["owner_framework_ns"] == item["owner_roundtrip_ns"] - receipt["elapsed_ns"] >= 0
            and item["inspection_ns"] >= 0, "complete durable state and measured owner overhead")
    for name, value in (("input", item["payload"]), ("state", target), ("output", output), ("receipt", receipt)):
        require(item[name + "_json_bytes"] == len(canonical(value)), "actual canonical serialized byte count")
    return target


def verify(evidence):
    validate_source_freeze()
    require(sha(HERE / "SOURCE_FREEZE.json") == sha(evidence / "SOURCE_FREEZE_USED.json")
            and read(evidence / "SOURCE_MANIFEST.json") == source_manifest(), "original executed source snapshot")
    live, cold, recovered = [read(evidence / (name + ".json")) for name in ("live", "cold", "pending-cold")]
    interrupted = read(evidence / "PENDING_NATIVE_RETURN.json")
    for report in (live, cold, recovered):
        require(report["status"] == "PASS" and report["library_sha256"] == LIBRARY_SHA256
                and report["source_manifest_sha256"] == sha(evidence / "SOURCE_MANIFEST.json")
                and report["source_freeze_sha256"] == sha(evidence / "SOURCE_FREEZE_USED.json"), "unchanged artifact and source identities")
    require(len({item["pid"] for item in (live, cold, recovered, interrupted)}) == 4, "four actual independent process identities")
    phases = read(evidence / "PHASE_EXITS.json")
    require(phases["status"] == "PASS" and [(row["phase"], row["exit_code"]) for row in phases["phases"]]
            == [("live", 0), ("cold", 0), ("pending-kill", 79), ("pending-cold", 0)], "actual four process exits")
    crash = read(evidence / "CRASH_STORAGE.json")
    require("owner.sqlite" in crash["files"], "raw interrupted storage snapshot retained before cold open")
    for name, pin in crash["files"].items():
        path = evidence / "pending_crash_raw" / name
        require(dict(bytes=path.stat().st_size, sha256=sha(path)) == pin, "original crash storage bytes")
    database = evidence / "owner.after_pending-cold.sqlite"
    require(sha(database) == sha(evidence / "owner.sqlite"), "closed final snapshot equals original main DB")
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "saved SQLite integrity")
        part, main = partition(), initial_state(db, partition())
        require(len(live["main"]) == 8 and [item["payload"]["value_q24"] for item in live["main"][:6]] == list(MAIN_VALUES),
                "fixed main fixture inputs retained")
        require(live["main"][6]["payload"]["value_q24"] == 0
                and live["main"][7]["payload"]["value_q24"] == 7 << 24
                and cold["follow"]["payload"]["value_q24"] == 8 << 24
                and cold["continued"]["payload"]["value_q24"] == 6 << 24,
                "fixed reset and cold continuation values")
        for index, item in enumerate(live["main"]):
            require(item["payload"]["operation"] == ("reset" if index == 6 else "push_read"), "fixed macro profile")
            main = verify_record(db, part, item, main)
        first_reads = [item["receipt"]["output"]["readout"] for item in live["main"][:6]]
        require([item["valid"] for item in first_reads] == [False] * 4 + [True] * 2
                and [item["value_q24"] for item in first_reads] == [0] * 5 + [1 << 24],
                "insufficient history and an actually observed zero remain distinct")
        for item, reason in zip(live["refusals"], ("stale_owner_epoch", "stale_state", "invalid_macro_frame"), strict=True):
            main = verify_record(db, part, item, main, refusal=reason)
        main = verify_record(db, part, cold["follow"], main)
        checkpoint = read(evidence / "RESTORE_CHECKPOINT.json")
        require(checkpoint["state"] == live["main"][4]["retained"]["state"]
                and cold["restored"]["state"] == checkpoint["state"] and cold["restored"]["epoch"] == 1,
                "real complete older checkpoint restored under a new owner epoch")
        main = verify_record(db, part, cold["stale"], checkpoint["state"], owner_epoch=1, refusal="stale_owner_epoch")
        main = verify_record(db, part, cold["continued"], main, owner_epoch=1)
        require(json.loads(db.execute("SELECT state FROM cells WHERE partition=?", (part.digest,)).fetchone()[0]) == main,
                "actual final main state")
        part, state = partition("pending"), initial_state(db, partition("pending"))
        require([item["payload"]["value_q24"] for item in live["pending_baseline"]] == list(PENDING_VALUES), "fixed nonempty interrupted baseline")
        for item in live["pending_baseline"]:
            state = verify_record(db, part, item, state)
        saved = read(evidence / "PENDING_INPUT.json")
        require(saved["checkpoint"]["state"] == state and saved["payload"]["value_q24"] == 6 << 24, "interrupted original source")
        _, _, proposals, _ = expected_macro(state, saved["payload"])
        require(len(proposals) == 2 and interrupted["proposal"] == proposals[0]
                and interrupted["native_calls"] == 1 and interrupted["retained"]["state"] == state,
                "actual PUSH completed before the absent READ and without state commit")
        pending = db.execute("SELECT status,receipt,reserved,payload FROM intents WHERE partition=? AND request='pending:macro'", (part.digest,)).fetchone()
        row = db.execute("SELECT state,sequence,remaining FROM cells WHERE partition=?", (part.digest,)).fetchone()
        require(pending[:3] == ("pending", None, 16) and json.loads(pending[3]) == saved["payload"]
                and json.loads(row[0]) == state and row[1] == saved["owner_status"]["sequence"]
                and row[2] == saved["owner_status"]["remaining_work_units"] - 16,
                "old state, pending intent and complete work reservation")
        require(recovered["owner_status"]["pending"] == ["pending:macro"] and recovered["native_calls"] == 0
                and recovered["rejected"] == ["same-request", "new-request", "checkpoint", "unknown-readback"], "no automatic pending replay")
        receipts = [json.loads(row[0]) for row in db.execute("SELECT receipt FROM intents WHERE status='committed'")]
        calls = sum(item["output"].get("costs", {}).get("native_calls", item["output"].get("native_calls", 0)) for item in receipts)
        work = sum(item["work_units"] for item in receipts)
        require(len(receipts) == 19 and sum(item["output"]["accepted"] for item in receipts) == 15
                and calls == 29 and work == 193
                and db.execute("SELECT count(*) FROM intents WHERE status='pending'").fetchone()[0] == 1
                and db.execute("SELECT count(*) FROM intents i JOIN population_partitions p ON p.partition=i.partition WHERE p.cell_id!='mem'").fetchone()[0] == 0,
                "full original owner commit and native cost ledger; other roles unused")
    require([live["native_calls"], cold["native_calls"], interrupted["native_calls"], recovered["native_calls"]] == [25, 4, 1, 0]
            and cold["replayed_original_receipts"] == 3 and cold["post_restore_historical_replay"], "fixed phase and replay totals")
    return dict(status="PASS_READ_ONLY", committed_macros=19, accepted_macros=15, preflight_refusals=4,
                committed_native_calls=calls, pending_native_calls=1, committed_work_units=work,
                pending_reserved_work_units=16, sqlite_sha256=sha(database), library_sha256=LIBRARY_SHA256,
                source_manifest_sha256=sha(evidence / "SOURCE_MANIFEST.json"), source_freeze_sha256=sha(evidence / "SOURCE_FREEZE_USED.json"),
                scope="original saved SQL and independent integer specification only; no native/owner rerun, original numeric-suite repetition or task-quality claim")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(args.output.resolve() not in (args.evidence / "owner.sqlite", args.evidence / "owner.after_pending-cold.sqlite"), "new report only")
    report = verify(args.evidence)
    write(args.output, report)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
