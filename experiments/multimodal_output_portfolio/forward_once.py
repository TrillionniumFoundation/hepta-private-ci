"""Opt-in, single-database entry claim for a previously admitted BASE or MEMORY ticket.

Prefer OwnerProcess.step for adapters that already own admission. This extension
covers a different local boundary: the caller has already obtained a pending
ticket and retains sole responsibility for completing it.
"""

from dataclasses import asdict

from .forward_meter import ForwardMeter
from .forward_process_interface_20261229.budget_types import (
    Binding, BudgetError, Ticket, canonical, digest_json,
)
from .forward_process_interface_20261229.shared_budget import BudgetOwner


class AlreadyClaimed(BudgetError):
    """This operation has already consumed its one local dispatch opportunity."""


class DispatchOwner(BudgetOwner):
    """An existing owner with a separate entry marker installed on fresh creation only."""

    @classmethod
    def create(cls, path):
        # The upstream creator requires a new file. Opening an owner never installs a table.
        obj = super().create(path)
        with obj._transaction() as db:
            db.execute(
                "CREATE TABLE forward_entries_v1 ("
                "run_id TEXT NOT NULL, operation_id TEXT NOT NULL, ticket_sha256 TEXT NOT NULL, "
                "PRIMARY KEY (run_id, operation_id), "
                "FOREIGN KEY (run_id, operation_id) REFERENCES operations(run_id, operation_id))"
            )
        return obj

    def _claim_entry(self, ticket, binding, action):
        if (not isinstance(ticket, Ticket) or not isinstance(binding, Binding)
                or ticket.action not in ("BASE", "MEMORY") or ticket.action != action):
            raise BudgetError("matching native dispatch ticket required")
        f = ticket.frontier
        key = (f.run_id, ticket.operation_id)
        # BEGIN IMMEDIATE, native frontier check, unique marker and commit precede all
        # controller work. No SQLite lock is held while the callable runs.
        with self._transaction() as db:
            if db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='forward_entries_v1'"
            ).fetchone() is None:
                raise BudgetError("a fresh dispatch owner is required")
            process = self._process(db, f, "pending")
            operation = db.execute(
                "SELECT process_id, ticket, outcome FROM operations WHERE run_id=? AND operation_id=?",
                key,
            ).fetchone()
            if (operation is None or operation["process_id"] != f.process_id
                    or operation["outcome"] != "pending"
                    or operation["ticket"] != canonical(asdict(ticket))
                    or process["pending_operation"] != ticket.operation_id
                    or process["binding"] != canonical(asdict(binding))):
                raise BudgetError("pending ticket or binding mismatch")
            if db.execute(
                "SELECT 1 FROM forward_entries_v1 WHERE run_id=? AND operation_id=?", key
            ).fetchone() is not None:
                raise AlreadyClaimed("dispatch opportunity already consumed")
            db.execute(
                "INSERT INTO forward_entries_v1 VALUES(?,?,?)",
                (*key, digest_json(asdict(ticket))),
            )

    def entry_claimed(self, ticket):
        """The marker establishes a committed claim only. It cannot establish a call or result."""
        if not isinstance(ticket, Ticket):
            raise BudgetError("native ticket required")
        with self._connect() as db:
            row = db.execute(
                "SELECT ticket_sha256 FROM forward_entries_v1 WHERE run_id=? AND operation_id=?",
                (ticket.frontier.run_id, ticket.operation_id),
            ).fetchone()
        if row is None:
            return False
        if row["ticket_sha256"] != digest_json(asdict(ticket)):
            raise BudgetError("ticket identity mismatch")
        return True


class SingleUseForwardMeter(ForwardMeter):
    """All participating callers must use this entry and the same local SQLite owner.

    A refusal, exception, or interruption after the claim never reopens it. No
    automatic retry, refund, completion or external delivery occurs.
    """

    def __init__(self, fast, memory_factory, *, owner, binding, **options):
        if not isinstance(owner, DispatchOwner):
            raise TypeError("DispatchOwner required")
        super().__init__(fast, memory_factory, owner=owner, binding=binding, **options)

    def _step(self, tokens, action, state, ticket):
        self._owner._claim_entry(ticket, self._binding, action)
        return super()._step(tokens, action, state, ticket)
