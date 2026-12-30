"""Single-host SQLite research owner; adapters cannot restore resource balances.

Only declared integer resource reservations are enforced. This module is not an
OS sandbox, distributed consensus mechanism or exactly-once output transport.
"""
import json
import os
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path

from .budget_types import (Binding, BudgetError, Cost, Frontier, Ticket,
                           action_set_digest, canonical, digest, identifier, integer)


SCHEMA = "hepta.shared-forward-budget.v1"
DDL = """
CREATE TABLE metadata (schema TEXT NOT NULL);
CREATE TABLE runs (
 run_id TEXT PRIMARY KEY, objective TEXT NOT NULL, initial TEXT NOT NULL,
 remaining TEXT NOT NULL, maximum_operations INTEGER NOT NULL,
 used_operations INTEGER NOT NULL DEFAULT 0);
CREATE TABLE processes (
 run_id TEXT NOT NULL, process_id TEXT NOT NULL, binding TEXT NOT NULL,
 actions TEXT NOT NULL, epoch INTEGER NOT NULL, revision INTEGER NOT NULL,
 state_digest TEXT NOT NULL, status TEXT NOT NULL, pending_operation TEXT,
 PRIMARY KEY (run_id, process_id), FOREIGN KEY (run_id) REFERENCES runs(run_id));
CREATE TABLE operations (
 run_id TEXT NOT NULL, operation_id TEXT NOT NULL, process_id TEXT NOT NULL,
 ticket TEXT NOT NULL, outcome TEXT NOT NULL, result_digest TEXT,
 PRIMARY KEY (run_id, operation_id),
 FOREIGN KEY (run_id, process_id) REFERENCES processes(run_id, process_id));
CREATE TABLE events (
 sequence INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL,
 process_id TEXT, kind TEXT NOT NULL, payload TEXT NOT NULL);
"""


class BudgetOwner:
    def __init__(self, path):
        self.path = Path(path).resolve(strict=True)
        with self._connect() as db:
            row = db.execute("SELECT schema FROM metadata").fetchone()
            if row is None or row[0] != SCHEMA:
                raise BudgetError("incompatible budget database")

    @classmethod
    def create(cls, path):
        path = Path(path).absolute()
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(descriptor)
        db = sqlite3.connect(str(path), isolation_level=None, timeout=2.0)
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.executescript(DDL)
            db.execute("INSERT INTO metadata VALUES (?)", (SCHEMA,))
        finally:
            db.close()
        return cls(path)

    @contextmanager
    def _connect(self):
        # mode=rw forbids recreating a missing owner file after a path mistake.
        db = sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True,
                             isolation_level=None, timeout=2.0)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            yield db
        finally:
            db.close()

    @contextmanager
    def _transaction(self):
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise

    @staticmethod
    def _event(db, run, process, kind, payload):
        db.execute("INSERT INTO events(run_id,process_id,kind,payload) VALUES(?,?,?,?)",
                   (run, process, kind, canonical(payload)))

    @staticmethod
    def _run(db, run):
        row = db.execute("SELECT * FROM runs WHERE run_id=?", (run,)).fetchone()
        if row is None:
            raise BudgetError("unknown run")
        return row

    @staticmethod
    def _process(db, frontier, required_status):
        if not isinstance(frontier, Frontier):
            raise BudgetError("invalid frontier type")
        row = db.execute("SELECT * FROM processes WHERE run_id=? AND process_id=?",
                         (frontier.run_id, frontier.process_id)).fetchone()
        if row is None:
            raise BudgetError("unknown process")
        actual = Frontier(row["run_id"], row["process_id"], row["epoch"],
                          row["revision"], row["state_digest"])
        if actual != frontier:
            raise BudgetError("stale or mismatched frontier")
        if row["status"] != required_status:
            raise BudgetError("process is not " + required_status)
        return row

    def create_run(self, run_id, limits, objective_digest, maximum_operations=1024):
        identifier(run_id)
        digest(objective_digest)
        integer(maximum_operations, "maximum operations")
        if not isinstance(limits, Cost) or not 1 <= maximum_operations <= 100_000:
            raise BudgetError("invalid run limits")
        encoded = canonical(asdict(limits))
        with self._transaction() as db:
            if db.execute("SELECT 1 FROM runs WHERE run_id=?", (run_id,)).fetchone():
                raise BudgetError("run already exists")
            db.execute("INSERT INTO runs VALUES(?,?,?,?,?,0)",
                       (run_id, objective_digest, encoded, encoded, maximum_operations))
            self._event(db, run_id, None, "create_run", {"limits": asdict(limits)})

    def register(self, run_id, process_id, binding, state_digest, allowed_actions):
        identifier(run_id)
        identifier(process_id)
        digest(state_digest)
        actions = tuple(allowed_actions)
        if not isinstance(binding, Binding) or binding.legal_actions_digest != action_set_digest(actions):
            raise BudgetError("action binding mismatch")
        frontier = Frontier(run_id, process_id, 0, 0, state_digest)
        with self._transaction() as db:
            run = self._run(db, run_id)
            if run["objective"] != binding.objective_digest:
                raise BudgetError("objective binding mismatch")
            count = db.execute("SELECT count(*) FROM processes WHERE run_id=?", (run_id,)).fetchone()[0]
            if count >= 64:
                raise BudgetError("process limit exceeded")
            if db.execute("SELECT 1 FROM processes WHERE run_id=? AND process_id=?",
                          (run_id, process_id)).fetchone():
                raise BudgetError("process already exists")
            db.execute("INSERT INTO processes VALUES(?,?,?,?,0,0,?,'active',NULL)",
                       (run_id, process_id, canonical(asdict(binding)),
                        canonical(sorted(actions)), state_digest))
            self._event(db, run_id, process_id, "register", asdict(frontier))
        return frontier

    def admit(self, frontier, operation_id, action, cost):
        identifier(operation_id)
        identifier(action)
        if not isinstance(cost, Cost):
            raise BudgetError("invalid cost type")
        with self._transaction() as db:
            process = self._process(db, frontier, "active")
            run = self._run(db, frontier.run_id)
            if action not in json.loads(process["actions"]):
                raise BudgetError("action unavailable")
            if run["used_operations"] >= run["maximum_operations"]:
                raise BudgetError("operation limit exceeded")
            if db.execute("SELECT 1 FROM operations WHERE run_id=? AND operation_id=?",
                          (frontier.run_id, operation_id)).fetchone():
                raise BudgetError("operation already admitted")
            remaining = Cost(**json.loads(run["remaining"])).subtract(cost)
            pending = Frontier(frontier.run_id, frontier.process_id, frontier.epoch,
                               integer(frontier.revision + 1, "revision"), frontier.state_digest)
            ticket = Ticket(pending, operation_id, action, cost)
            db.execute("UPDATE runs SET remaining=?, used_operations=used_operations+1 WHERE run_id=?",
                       (canonical(asdict(remaining)), frontier.run_id))
            db.execute("UPDATE processes SET revision=?, status='pending', pending_operation=? "
                       "WHERE run_id=? AND process_id=?",
                       (pending.revision, operation_id, frontier.run_id, frontier.process_id))
            db.execute("INSERT INTO operations VALUES(?,?,?,?, 'pending', NULL)",
                       (frontier.run_id, operation_id, frontier.process_id, canonical(asdict(ticket))))
            self._event(db, frontier.run_id, frontier.process_id, "admit", asdict(ticket))
        return ticket

    def complete(self, ticket, new_state_digest, outcome="succeeded"):
        if not isinstance(ticket, Ticket) or outcome not in ("succeeded", "failed", "stopped"):
            raise BudgetError("invalid completion")
        digest(new_state_digest)
        frontier = ticket.frontier
        completed = Frontier(frontier.run_id, frontier.process_id, frontier.epoch,
                             frontier.revision, new_state_digest)
        with self._transaction() as db:
            process = self._process(db, frontier, "pending")
            row = db.execute("SELECT * FROM operations WHERE run_id=? AND operation_id=?",
                             (frontier.run_id, ticket.operation_id)).fetchone()
            if (row is None or row["outcome"] != "pending" or
                    row["ticket"] != canonical(asdict(ticket)) or
                    process["pending_operation"] != ticket.operation_id):
                raise BudgetError("ticket mismatch")
            status = {"succeeded": "active", "failed": "failed", "stopped": "stopped"}[outcome]
            db.execute("UPDATE processes SET state_digest=?,status=?,pending_operation=NULL "
                       "WHERE run_id=? AND process_id=?",
                       (new_state_digest, status, frontier.run_id, frontier.process_id))
            db.execute("UPDATE operations SET outcome=?,result_digest=? WHERE run_id=? AND operation_id=?",
                       (outcome, new_state_digest, frontier.run_id, ticket.operation_id))
            self._event(db, frontier.run_id, frontier.process_id, "complete",
                        {"frontier": asdict(completed), "operation_id": ticket.operation_id,
                         "outcome": outcome})
        return completed

    def restore(self, frontier, binding):
        if not isinstance(binding, Binding):
            raise BudgetError("invalid binding type")
        with self._transaction() as db:
            process = self._process(db, frontier, "active")
            if process["binding"] != canonical(asdict(binding)):
                raise BudgetError("restore binding mismatch")
            restored = Frontier(frontier.run_id, frontier.process_id,
                                integer(frontier.epoch + 1, "epoch"), frontier.revision,
                                frontier.state_digest)
            db.execute("UPDATE processes SET epoch=? WHERE run_id=? AND process_id=?",
                       (restored.epoch, frontier.run_id, frontier.process_id))
            self._event(db, frontier.run_id, frontier.process_id, "restore", asdict(restored))
        return restored

    def inspect(self, run_id):
        identifier(run_id)
        with self._connect() as db:
            db.execute("BEGIN")
            run = dict(self._run(db, run_id))
            processes = [dict(row) for row in db.execute(
                "SELECT * FROM processes WHERE run_id=? ORDER BY process_id", (run_id,))]
            operations = [dict(row) for row in db.execute(
                "SELECT * FROM operations WHERE run_id=? ORDER BY operation_id", (run_id,))]
            events = [dict(row) for row in db.execute(
                "SELECT * FROM events WHERE run_id=? ORDER BY sequence", (run_id,))]
            db.execute("COMMIT")
        run["initial"] = json.loads(run["initial"])
        run["remaining"] = json.loads(run["remaining"])
        for process in processes:
            process["binding"] = json.loads(process["binding"])
            process["actions"] = json.loads(process["actions"])
        for operation in operations:
            operation["ticket"] = json.loads(operation["ticket"])
        for event in events:
            event["payload"] = json.loads(event["payload"])
        return {"run": run, "processes": processes, "operations": operations, "events": events}

    def reservation_projection(self, run_id):
        # Management events/epochs are deliberately absent from this projection.
        return [{"process_id": row["process_id"], "operation_id": row["operation_id"],
                 "action": row["ticket"]["action"], "reserved_cost": row["ticket"]["cost"],
                 "outcome": row["outcome"], "result_digest": row["result_digest"]}
                for row in self.inspect(run_id)["operations"]]
