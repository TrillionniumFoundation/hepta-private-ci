"""Independent read-only evidence checks; imports neither CellOwner nor native runtime.

Recompute each committed transition with the separate integer oracle and inspect
SQLite snapshots. This checks consistency, not an untrusted host's authenticity.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import struct

from reference import HEADER, next_checkpoint, transition

OPS = {"write": 1, "hold": 2, "read": 3, "reset": 4}
REJECT = {0xFFFFFFFF: "invalid_frame", 0xFFFFFFFE: "stale_kernel_state",
          0xFFFFFFFD: "occupied_write", 0xFFFFFFFC: "counter_exhausted"}


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def inspect_database(path):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    states, receipts, native_calls, native_ns = {}, {}, 0, 0
    try:
        require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "SQLite integrity")
        cells = {row["partition"]: dict(row) for row in db.execute("SELECT * FROM cells")}

        def retain(part, state):
            if "checkpoint_hex" in state:
                raw = bytes.fromhex(state["checkpoint_hex"])
                require(raw.hex() == state["checkpoint_hex"], "canonical checkpoint bytes")
                states[(part, digest(raw))] = state

        for row in db.execute("SELECT * FROM checkpoints"):
            require(digest(row["snapshot"].encode()) == row["digest"], "original checkpoint identity")
            retain(row["partition"], json.loads(row["snapshot"])["state"])
        for part, cell in cells.items():
            retain(part, json.loads(cell["state"]))
        intents = [dict(row) for row in db.execute("SELECT * FROM intents")]
        intents.sort(key=lambda row: (row["partition"], json.loads(row["receipt"])["sequence"] if row["receipt"] else 2**64))
        for row in intents:
            identity_digest = digest(row["identity"].encode())
            require(digest(encoded([identity_digest, row["generation"], row["payload"], row["view"], row["budget"]])) == row["fingerprint"], "original owner request fingerprint")
            if row["status"] == "pending":
                require(row["receipt"] is None, "pending has no fabricated receipt")
                continue
            receipt, payload = json.loads(row["receipt"]), json.loads(row["payload"])
            require(row["status"] == receipt["status"] == "committed" and receipt["state_applied"] is True
                    and receipt["request_id"] == row["request"] and receipt["partition_digest"] == row["partition"]
                    and receipt["epoch"] == row["generation"] and receipt["identity_digest"] == identity_digest,
                    "committed request/identity/epoch")
            out = receipt["output"]
            state = states[(row["partition"], out["source_checkpoint_sha256"])]
            source = bytes.fromhex(state["checkpoint_hex"])
            width = HEADER.unpack_from(source)[1]
            require(out["owner_epoch"] == row["generation"], "real owner epoch in component result")
            host_reason = ("stale_owner_epoch" if payload["owner_epoch"] != row["generation"] else
                           "stale_checkpoint" if payload["source_checkpoint_sha256"] != digest(source) else None)
            updated, work = state, 1
            if host_reason is not None:
                require(out["reason"] == host_reason and not out["accepted"] and out["native_calls"] == 0, "host stale rejection")
            else:
                command = HEADER.pack(1, OPS[payload["operation"]], payload["kernel_generation"], payload["memory_epoch"],
                                      payload["revision"], payload["request_sequence"], payload["target_epoch"], 0)
                command += struct.pack("<" + "i" * width, *payload["values_q24"])
                status, output = transition(source, b"\x6d" * (80 + 8 * width), command)
                require(out["native_calls"] == 1 and out["native_status"] == status and out["native_ns"] >= 0, "recorded native status/cost")
                work = width + 1
                native_calls += 1
                native_ns += out["native_ns"]
                if status in REJECT:
                    require(not out["accepted"] and out["reason"] == REJECT[status], "native rejected result")
                else:
                    retained = next_checkpoint(output)
                    updated = dict(state, checkpoint_hex=retained.hex())
                    valid, epoch = struct.unpack_from("<QQ", output)
                    values = list(struct.unpack_from("<" + "i" * width, output, 80 + 4 * width))
                    require(out["accepted"] and out["reason"] == "accepted"
                            and (out["read_valid"], out["read_epoch"], out["values_q24"]) == (valid, epoch, values)
                            and out["checkpoint_sha256"] == digest(retained), "full independent transition and readout")
            require(receipt["state_digest"] == digest(encoded(updated)) and receipt["work_units"] == work, "committed state bytes and work")
            retain(row["partition"], updated)
            receipts[(row["partition"], row["request"])] = row
        for part, cell in cells.items():
            relevant = [row for row in intents if row["partition"] == part]
            charged = sum(json.loads(row["receipt"])["work_units"] if row["receipt"] else row["reserved"] for row in relevant)
            epochs = db.execute("SELECT count(*) FROM history WHERE partition=?", (part,)).fetchone()[0]
            require(cell["remaining"] == 10000 - charged and cell["sequence"] == len([row for row in relevant if row["receipt"]]) + epochs - 1,
                    "retained reservation/cost and lifecycle sequence")
        return dict(cells=cells, intents=intents, receipts=receipts, native_calls=native_calls, native_ns=native_ns)
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    reports = {name: read(args.evidence / (name + ".json")) for name in ("live", "cold", "pending-cold")}
    require(all(value["status"] == "PASS" for value in reports.values()), "all real owner phases passed")
    require(len({value["pid"] for value in reports.values()}) == 3, "three successful phases used separate processes")
    require(len({value["library_sha256"] for value in reports.values()}) == 1
            and all(value["owner_source_manifest_sha256"] == digest((args.evidence / "OWNER_SOURCE_MANIFEST.json").read_bytes()) for value in reports.values()), "frozen library/source identity")
    checked = {name: inspect_database(args.evidence / ("owner.after_" + name + ".sqlite")) for name in reports}
    prior_calls = prior_ns = 0
    prior_receipts = {}
    for name in ("live", "cold", "pending-cold"):
        data, report = checked[name], reports[name]
        require(all(data["receipts"].get(key) == value for key, value in prior_receipts.items()), "old intent and receipt bytes were rewritten")
        require(data["native_calls"] - prior_calls == report["native_calls"]
                and data["native_ns"] - prior_ns == report["native_ns"], "original committed native cost, no replay double count")
        prior_calls, prior_ns, prior_receipts = data["native_calls"], data["native_ns"], data["receipts"]
    pending = [row for row in checked["pending-cold"]["intents"] if row["status"] == "pending"]
    require(len(pending) == 1 and pending[0]["request"] == "pending:first" and reports["pending-cold"]["native_calls"] == 0,
            "pending retained without replay")
    crash = read(args.evidence / "PENDING_NATIVE_RETURN.json")
    require(crash["native_calls"] == 1 and crash["native_status"] == 120, "one pre-commit native return")
    require(reports["live"]["native_calls"] == 10 and reports["cold"]["native_calls"] == 2, "predeclared actual call counts")
    result = dict(status="PASS", checker_sha256=digest(Path(__file__).read_bytes()),
                  evidence_files={path.name: digest(path.read_bytes()) for path in sorted(args.evidence.iterdir()) if path.is_file()},
                  committed_intents=len(prior_receipts), committed_native_calls=prior_calls,
                  precommit_native_calls_without_receipt=1, pending_native_cost="unknown in owner ledger; not imputed as zero",
                  scope="read-only independent transition/receipt/cost consistency; execution provenance requires retained root process logs")
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({key: result[key] for key in ("status", "committed_intents", "committed_native_calls", "precommit_native_calls_without_receipt")}))


if __name__ == "__main__":
    main()
