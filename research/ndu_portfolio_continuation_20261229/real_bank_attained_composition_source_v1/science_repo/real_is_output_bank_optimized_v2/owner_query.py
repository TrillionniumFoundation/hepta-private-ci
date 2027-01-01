"""One bounded read-only transaction; no restore, ack, or owner mutation."""
import os
import sqlite3
import stat
from pathlib import Path

from joint_state_v1.joint_owner import JointOwner, PROFILE
from .common import close_preserving
from .contract import (need, identifier, MODEL_SNAPSHOT_CAP, CONTROL_SNAPSHOT_CAP,
                       EMISSION_CAP)

TABLE_LIMITS = {"processes": 5, "operations": 12, "joint_batches": 4, "events": 38}
TEXT_CAP = 131072


def _rows(db, sql, params, limit, m):
    m.work.check()
    rows = db.execute(sql, params).fetchmany(limit + 1)
    need(len(rows) <= limit, "OWNER_ROW_CAP")
    values = [dict(row) for row in rows]
    total = 0
    for row in values:
        for value in row.values():
            need(value is None or type(value) in (str, int, bytes), "OWNER_SCALAR_TYPE")
            if type(value) is str:
                total += len(value.encode("utf-8"))
                need(total <= TEXT_CAP, "OWNER_TEXT_CAP")
            elif type(value) is int:
                need(0 <= value < 1 << 63, "OWNER_INTEGER_CAP")
    m.work.check()
    return values


def _one(db, sql, params, m):
    rows = _rows(db, sql, params, 1, m)
    need(len(rows) == 1, "OWNER_REQUIRED_ROW")
    return rows[0]


def _blobs(db, run, m):
    snaps = _rows(db, "SELECT run_id,process_id,revision,state_digest,payload_digest,"
        "length(payload) AS byte_count FROM snapshots WHERE run_id=? ORDER BY process_id LIMIT 6",
        (run,), 5, m)
    outputs = _rows(db, "SELECT run_id,operation_id,process_id,emission_digest,acknowledged,"
        "length(emission) AS byte_count FROM outbox WHERE run_id=? ORDER BY operation_id LIMIT 13",
        (run,), 12, m)
    def length_gate():
        tag = m.trace.get("owner_observation_tag")
        caps = m.trace.get("owner_byte_limits", {})
        need(tag in ("preclose", "postclose") and tag in caps,
             "PREDECLARED_OWNER_OBSERVATION")
        lengths = [row["byte_count"] for row in snaps + outputs]
        need(all(type(n) is int and n >= 0 for n in lengths), "OWNER_RAW_LENGTHS")
        size = sum(lengths)
        m.trace.setdefault("owner_byte_observations", []).append(
            dict(tag=tag, byte_count=size, predeclared_cap=caps[tag],
                 blob_bytes_read_so_far=0))
        need(size <= caps[tag], "OPTIMIZED_OWNER_BYTE_PROFILE")
    m.step("owner_rows", 4096, length_gate)
    for row in snaps:
        cap = CONTROL_SNAPSHOT_CAP if row["process_id"] == "controller" else MODEL_SNAPSHOT_CAP
        need(type(row["byte_count"]) is int and 0 < row["byte_count"] <= cap,
             "BANK_SNAPSHOT_HARD_CAP")
        def read(row=row):
            return _one(db, "SELECT payload FROM snapshots WHERE run_id=? AND process_id=?",
                        (run, row["process_id"]), m)["payload"]
        row["payload"] = m.step("owner_rows", 2 * row["byte_count"] + 256, read)
        m.trace["owner_byte_observations"][-1]["blob_bytes_read_so_far"] += len(row["payload"])
        need(type(row["payload"]) is bytes and len(row["payload"]) == row["byte_count"],
             "SNAPSHOT_BYTE_IDENTITY")
    for row in outputs:
        need(type(row["byte_count"]) is int and 0 <= row["byte_count"] <= EMISSION_CAP,
             "BANK_OUTBOX_HARD_CAP")
        def read(row=row):
            return _one(db, "SELECT emission FROM outbox WHERE run_id=? AND operation_id=?",
                        (run, row["operation_id"]), m)["emission"]
        row["emission"] = m.step("owner_rows", 2 * row["byte_count"] + 256, read)
        m.trace["owner_byte_observations"][-1]["blob_bytes_read_so_far"] += len(row["emission"])
        need(type(row["emission"]) is bytes and len(row["emission"]) == row["byte_count"],
             "OUTBOX_BYTE_IDENTITY")
    return snaps, outputs


def transact(owner, run, m, inspect, fresh=False):
    need(type(owner) is JointOwner, "ORIGINAL_JOINT_OWNER")
    identifier(run)
    def transaction():
        path = Path(owner.path)
        need(path.is_absolute() and not path.is_symlink()
             and path.resolve(strict=True) == path, "ACTUAL_OWNER_PATH")
        before = os.stat(path, follow_symlinks=False)
        need(stat.S_ISREG(before.st_mode), "ACTUAL_OWNER_FILE")
        db, primary = None, None
        try:
            db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True,
                                 isolation_level=None, timeout=2.0)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            for table in ("metadata", "durable_profile", "joint_profile"):
                need(_one(db, "SELECT schema FROM " + table + " LIMIT 2", (), m)["schema"]
                     == PROFILE, "ORIGINAL_OWNER_PROFILE")
            if fresh:
                need(not _rows(db, "SELECT run_id FROM runs WHERE run_id=? LIMIT 2",
                               (run,), 1, m), "FRESH_RUN_REQUIRED_NO_REPLAY")
                value = dict(path=str(path), device=before.st_dev, inode=before.st_ino,
                             run_id=run, previously_present=False)
            else:
                view = dict(run=_one(db, "SELECT * FROM runs WHERE run_id=?", (run,), m),
                    retention=_one(db, "SELECT * FROM durable_limits WHERE run_id=?", (run,), m),
                    joint=_one(db, "SELECT * FROM joint_runs WHERE run_id=?", (run,), m))
                for table, cap in TABLE_LIMITS.items():
                    order = "sequence" if table == "events" else "rowid"
                    view[table] = _rows(db, "SELECT * FROM " + table
                        + " WHERE run_id=? ORDER BY " + order + " LIMIT " + str(cap + 1),
                        (run,), cap, m)
                view["snapshots"], view["outbox"] = _blobs(db, run, m)
                m.trace["owner_raw_view"] = view
                value = inspect(view)
            db.execute("COMMIT")
            after = os.stat(path, follow_symlinks=False)
            need((after.st_dev, after.st_ino) == (before.st_dev, before.st_ino),
                 "OWNER_PATH_REPLACED")
            return value
        except BaseException as error:
            primary = error
            m.fail(error)
            if db is not None:
                try:
                    if db.in_transaction:
                        db.execute("ROLLBACK")
                except BaseException as secondary:
                    m.fail(secondary)
            raise
        finally:
            if db is not None:
                close_preserving(db.close, primary, m)
    return m.step("fresh_run" if fresh else "owner_read", 262144, transaction)
