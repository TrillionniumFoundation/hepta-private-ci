"""Durable owner binding for HIA slot leases on the service's original journal.

Owner names are administrator-bound session identities, not authentication.
Every acquisition and its owner record commit in the same SQLite transaction.
Native invocation intent commits before execution. An unfinished invocation is
UNKNOWN: this module neither replays it nor releases its retained generation.
All calls for a managed lease must use this API; the public legacy service
entrypoints reject managed leases. This module does not infer crash termination.
"""
from __future__ import annotations

from contextlib import contextmanager
import time

from .hia_agent_store import decode_data, reject, uint64, wire


OWNERS = "hia_owned_lease_owners_v1"
LEASES = "hia_owned_leases_v1"
CALLS = "hia_owned_lease_calls_v1"


def _identifier(value, label):
    if not (type(value) is str and 1 <= len(value) <= 192 and value.isascii()
            and value[0].isalnum()
            and all(char.isalnum() or char in "_.:/-" for char in value)):
        reject("E_HIA_OWNED_LEASE_ARGUMENT", label + " must be a complete ASCII identifier")
    return value


def _frozen(value):
    return decode_data(wire(value))


def _text(value):
    return wire(value).decode("utf-8")


def _bind_transition(view, binding):
    from .hia_owned_lease_transition_native import selected_owned_lease_transition
    view._transition = selected_owned_lease_transition()
    view._transition_identity = (view._transition._observation_identity()
                                 if view._transition is not None else None)
    value = {"schema": "hepta.hia.owned-slot-leases.v1", "owner": view.owner,
             "session": _frozen(binding), "implementation": _frozen(view.service.identities)}
    if view._transition_identity is not None:
        value["native_transition"] = view._transition_identity
    view.binding = _text(value)


def reject_managed_lease(service, lease):
    """Keep legacy public invoke/release from bypassing the owner call fence."""
    if type(lease) is not dict or type(lease.get("id")) is not str:
        return  # The original service validates malformed legacy input.
    with service.store.lock:
        db = service.store.db
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                            (LEASES,)).fetchone()
        if exists is not None and db.execute(
                "SELECT 1 FROM " + LEASES + " WHERE lease_id=?", (lease["id"],)).fetchone() is not None:
            reject("E_HIA_OWNED_LEASE_REQUIRED", "managed lease requires its durable owner API",
                   retry_action="inspect_owner_request")


class OwnedSlotLeases:
    """One immutable Runtime-session binding, with restart-safe request keys.

    ``binding`` must be supplied by the trusted Runtime session owner. It should
    include the frozen worker/package, model/program and evaluation identities.
    Service implementation identities are also retained, so changed code cannot
    silently adopt a previous session. This object never closes a shared service.
    """

    def __init__(self, service, owner, binding):
        self.service, self.store = service, service.store
        self.owner = _identifier(owner, "owner")
        if type(binding) is not dict or not binding:
            reject("E_HIA_OWNED_LEASE_ARGUMENT", "binding must be a nonempty owner-supplied object")
        _bind_transition(self, binding)
        self._guard()
        with self._transaction((1, 2)):
            db = self.store.db
            db.execute("CREATE TABLE IF NOT EXISTS " + OWNERS + " ("
                       "owner TEXT PRIMARY KEY, binding TEXT NOT NULL, "
                       "state TEXT NOT NULL CHECK(state IN ('open','closing','closed')))")
            db.execute("CREATE TABLE IF NOT EXISTS " + LEASES + " ("
                       "owner TEXT NOT NULL, request_id TEXT NOT NULL, request TEXT NOT NULL, "
                       "lease_id TEXT NOT NULL UNIQUE, lease TEXT NOT NULL, "
                       "state TEXT NOT NULL CHECK(state IN ('active','released')), "
                       "release_result TEXT, acquired_ns TEXT NOT NULL, released_ns TEXT, "
                       "PRIMARY KEY(owner,request_id))")
            db.execute("CREATE TABLE IF NOT EXISTS " + CALLS + " ("
                       "owner TEXT NOT NULL, request_id TEXT NOT NULL, "
                       "acquire_request_id TEXT NOT NULL, request TEXT NOT NULL, "
                       "state TEXT NOT NULL CHECK(state IN ('pending','complete')), "
                       "result TEXT, started_ns TEXT NOT NULL, completed_ns TEXT, "
                       "PRIMARY KEY(owner,request_id))")
            db.execute("CREATE INDEX IF NOT EXISTS hia_owned_lease_pending_v1 ON "
                       + CALLS + " (owner,acquire_request_id,state)")
            row = db.execute("SELECT binding FROM " + OWNERS + " WHERE owner=?", (self.owner,)).fetchone()
            if row is None:
                db.execute("INSERT INTO " + OWNERS + " VALUES (?,?,'open')", (self.owner, self.binding))
            elif row["binding"] != self.binding:
                reject("E_HIA_OWNED_LEASE_BINDING", "owner already belongs to a different immutable session")

    def _guard(self):
        self.service._reject_hosted_execution()
        self.service._check_journal_replay_identity()
        from .hia_owned_lease_transition_native import selected_owned_lease_transition
        current = selected_owned_lease_transition()
        identity = current._observation_identity() if current is not None else None
        if identity != self._transition_identity:
            reject("E_HIA_OWNED_LEASE_BINDING", "native owner transition selection changed")

    @contextmanager
    def _transaction(self, allowed=()):
        with self.store.transaction():
            if self._transition is not None:
                from .hia_owned_lease_transition_native import snapshot
                before = snapshot(self.store.db)
            yield
            self._guard()
            if self._transition is not None:
                self._transition.verify(before, snapshot(self.store.db), allowed)

    def _owner(self):
        row = self.store.db.execute("SELECT * FROM " + OWNERS + " WHERE owner=?", (self.owner,)).fetchone()
        if row is None or row["binding"] != self.binding:
            reject("E_HIA_OWNED_LEASE_BINDING", "owner journal binding is missing or changed")
        return row

    def _lease_row(self, request_id):
        row = self.store.db.execute("SELECT * FROM " + LEASES + " WHERE owner=? AND request_id=?",
                                    (self.owner, request_id)).fetchone()
        if row is None:
            reject("E_HIA_OWNED_LEASE_UNKNOWN", "no acquisition has committed for this owner/request key",
                   retry_action="inspect_owner_request")
        return row

    def _pending(self, acquire_request_id):
        return self.store.db.execute("SELECT request_id FROM " + CALLS
                                     + " WHERE owner=? AND acquire_request_id=? AND state='pending'",
                                     (self.owner, acquire_request_id)).fetchall()

    def acquire(self, request_id, target_slot, *, expected_generation, expected_artifact):
        """Atomically pin and bind a generation; same-key retries never repin.

        The caller must persist ``request_id`` before dispatch. After an unknown
        transport result, query this original key with ``lookup``. Creating a new
        key is a new explicit acquisition, not recovery of the previous one.
        """
        self._guard()
        request_id = _identifier(request_id, "acquisition request_id")
        target_slot = _identifier(target_slot, "target_slot")
        uint64(expected_generation, "expected_generation")
        if type(expected_artifact) is not dict:
            reject("E_HIA_OWNED_LEASE_ARGUMENT", "expected_artifact must be a complete artifact reference")
        request = _text({"target_slot": target_slot, "expected_generation": expected_generation,
                         "expected_artifact": _frozen(expected_artifact)})
        with self._transaction((4,)):
            owner = self._owner()
            row = self.store.db.execute("SELECT * FROM " + LEASES + " WHERE owner=? AND request_id=?",
                                        (self.owner, request_id)).fetchone()
            if row is not None:
                if row["request"] != request:
                    reject("E_HIA_OWNED_LEASE_CONFLICT", "acquisition request_id has different frozen content")
                if row["state"] != "active" or owner["state"] != "open":
                    reject("E_HIA_OWNED_LEASE_CLOSED", "historical acquisition is inspectable but cannot reopen")
                return _frozen(self.service._lease(decode_data(row["lease"])))
            if owner["state"] != "open":
                reject("E_HIA_OWNED_LEASE_CLOSED", "owner is closed to new acquisitions")
            # Exactly the two original acquire_slot paths, on the original active
            # connection. Neither adapter opens or commits a transaction here.
            if self.service._slot_ledger is not None:
                lease = self.service._slot_ledger.acquire(target_slot, self.service._slot_snapshot,
                                                         self.service._native)
            else:
                lease = self.service._reference_slot_acquire(target_slot)
            lease = _frozen(lease)
            expected = decode_data(request)
            if (lease["slot"] != target_slot or lease["generation"] != expected["expected_generation"]
                    or lease["artifact"] != expected["expected_artifact"]):
                reject("E_HIA_OWNED_LEASE_GENERATION", "slot does not match the frozen generation/artifact")
            self.store.db.execute("INSERT INTO " + LEASES
                                  + " VALUES (?,?,?,?,?,'active',NULL,?,NULL)",
                                  (self.owner, request_id, request, lease["id"], _text(lease), str(time.time_ns())))
            return _frozen(lease)

    def lookup(self, request_id):
        """Read only the original acquisition key, including an unreturned commit."""
        self._guard()
        request_id = _identifier(request_id, "acquisition request_id")
        with self._transaction():
            owner, row = self._owner(), self._lease_row(request_id)
            return {"owner": self.owner, "owner_state": owner["state"], "request_id": request_id,
                    "request": decode_data(row["request"]), "lease": decode_data(row["lease"]),
                    "state": row["state"], "pending_invocations": [r["request_id"] for r in self._pending(request_id)],
                    "release_result": decode_data(row["release_result"]) if row["release_result"] else None}

    def invoke(self, acquire_request_id, request_id, function, arguments):
        """Execute once, or replay a confirmed durable response without execution."""
        self._guard()
        acquire_request_id = _identifier(acquire_request_id, "acquisition request_id")
        request_id = _identifier(request_id, "invocation request_id")
        function = _identifier(function, "function")
        arguments = _frozen(list(arguments) if type(arguments) is tuple else arguments)
        # The service also touches its journal while retaining native buffers.
        # Hold its RLock across execution to prevent another thread on this same
        # connection from accidentally sharing a transaction. Other processes
        # can still observe the committed pending row and must keep it fenced.
        with self.store.lock:
            with self._transaction((5,)):
                owner, lease_row = self._owner(), self._lease_row(acquire_request_id)
                lease = decode_data(lease_row["lease"])
                request = _text({"acquire_request_id": acquire_request_id, "lease": lease,
                                 "function": function, "arguments": arguments})
                existing = self.store.db.execute("SELECT * FROM " + CALLS + " WHERE owner=? AND request_id=?",
                                                 (self.owner, request_id)).fetchone()
                if existing is not None:
                    if existing["request"] != request:
                        reject("E_HIA_OWNED_LEASE_CONFLICT", "invocation request_id has different frozen content")
                    if existing["state"] == "complete":
                        return decode_data(existing["result"])
                    reject("E_HIA_OWNED_INVOCATION_UNKNOWN", "invocation intent has no durable terminal receipt",
                           retry_action="inspect_owner_request")
                if owner["state"] != "open" or lease_row["state"] != "active":
                    reject("E_HIA_OWNED_LEASE_CLOSED", "owner/lease is closed to new invocations")
                self.service._lease(lease)
                if self._pending(acquire_request_id):
                    reject("E_HIA_OWNED_INVOCATION_UNKNOWN", "another unfinished invocation fences this lease",
                           retry_action="inspect_owner_request")
                self.store.db.execute("INSERT INTO " + CALLS + " VALUES (?,?,?,?,'pending',NULL,?,NULL)",
                                      (self.owner, request_id, acquire_request_id, request, str(time.time_ns())))
            # No retry or release in an exception path: even a raised exception
            # may follow a native side effect that lacks a termination receipt.
            result = self.service._invoke_lease_body(lease, function, arguments)
            result = _frozen(result)
            if (type(result) is not dict or result.get("termination_confirmed") is not True
                    or result.get("generation") != lease["generation"]
                    or result.get("artifact") != lease["artifact"]):
                reject("E_HIA_OWNED_INVOCATION_UNKNOWN", "native result lacks matching confirmed termination",
                       retry_action="inspect_owner_request")
            with self._transaction((6,)):
                self._owner()
                row = self.store.db.execute("SELECT * FROM " + CALLS + " WHERE owner=? AND request_id=?",
                                            (self.owner, request_id)).fetchone()
                if row is None or row["state"] != "pending" or row["request"] != request:
                    reject("E_HIA_OWNED_LEASE_BINDING", "invocation journal changed before terminal commit")
                self.service._lease(lease)
                self.store.db.execute("UPDATE " + CALLS
                                      + " SET state='complete',result=?,completed_ns=? WHERE owner=? AND request_id=?",
                                      (_text(result), str(time.time_ns()), self.owner, request_id))
            return _frozen(result)

    def release(self, acquire_request_id):
        """Idempotent, atomic release; unfinished calls always retain the lease."""
        self._guard()
        acquire_request_id = _identifier(acquire_request_id, "acquisition request_id")
        with self._transaction((7,)):
            self._owner()
            row = self._lease_row(acquire_request_id)
            if row["state"] == "released":
                return decode_data(row["release_result"])
            if self._pending(acquire_request_id):
                reject("E_HIA_OWNED_INVOCATION_UNKNOWN", "unfinished native invocation prevents lease release",
                       retry_action="inspect_owner_request")
            lease = decode_data(row["lease"])
            if self.service._slot_ledger is not None:
                result = self.service._slot_ledger.release(lease)
            else:
                result = self.service._reference_slot_release(lease)
            if (type(result) is not dict or result.get("released") is not True
                    or result.get("generation") != lease["generation"]):
                reject("E_HIA_OWNED_LEASE_BINDING", "release did not confirm the retained generation")
            result = _frozen(result)
            self.store.db.execute("UPDATE " + LEASES
                                  + " SET state='released',release_result=?,released_ns=? WHERE owner=? AND request_id=?",
                                  (_text(result), str(time.time_ns()), self.owner, acquire_request_id))
            return result

    def close(self, *, expected_acquisitions=None):
        """Fence new work, release every safe lease, retain each blocked lease.

        Failure on one lease does not skip cleanup of another. ``closed=False``
        is a real unresolved state, not a successful close receipt. Reopening
        this owner cannot admit new calls, even after process restart.
        """
        self._guard()
        expected = None
        if expected_acquisitions is not None:
            if type(expected_acquisitions) is not dict:
                reject("E_HIA_OWNED_LEASE_ARGUMENT", "expected acquisitions must be a fixed mapping")
            expected = {}
            for key, request in expected_acquisitions.items():
                _identifier(key, "acquisition request_id")
                if type(request) is not dict or set(request) != {
                        "target_slot", "expected_generation", "expected_artifact"}:
                    reject("E_HIA_OWNED_LEASE_ARGUMENT", "expected acquisition request is malformed")
                expected[key] = _text(request)
        with self._transaction((8,)):
            self._owner()
            # Validate and fence in the same transaction, before any release.
            # New owned acquisitions cannot slip between observation and close.
            if expected is not None:
                rows = self.store.db.execute("SELECT request_id,request,lease FROM " + LEASES
                                             + " WHERE owner=?", (self.owner,)).fetchall()
                for row in rows:
                    if row["request_id"] not in expected or row["request"] != expected[row["request_id"]]:
                        reject("E_HIA_OWNED_LEASE_BINDING", "owner contains an acquisition outside the frozen close plan")
                    lease, request = decode_data(row["lease"]), decode_data(row["request"])
                    if (lease["slot"] != request["target_slot"]
                            or lease["generation"] != request["expected_generation"]
                            or lease["artifact"] != request["expected_artifact"]):
                        reject("E_HIA_OWNED_LEASE_BINDING", "lease differs from the frozen close plan")
            self.store.db.execute("UPDATE " + OWNERS + " SET state='closing' WHERE owner=? AND state='open'",
                                  (self.owner,))
            requests = [row["request_id"] for row in self.store.db.execute(
                "SELECT request_id FROM " + LEASES + " WHERE owner=? AND state='active' ORDER BY request_id",
                (self.owner,)).fetchall()]
        released, blocked = [], []
        for request_id in requests:
            try:
                self.release(request_id)
                released.append(request_id)
            except Exception as error:
                blocked.append({"request_id": request_id,
                                "code": getattr(error, "code", type(error).__name__)})
        with self._transaction((9,)):
            self._owner()
            active = [row["request_id"] for row in self.store.db.execute(
                "SELECT request_id FROM " + LEASES + " WHERE owner=? AND state='active' ORDER BY request_id",
                (self.owner,)).fetchall()]
            if not active:
                self.store.db.execute("UPDATE " + OWNERS + " SET state='closed' WHERE owner=?", (self.owner,))
        return {"owner": self.owner, "closed": not active, "state": "closing" if active else "closed",
                "released": released, "active": active, "blocked": blocked}

    @classmethod
    def observe(cls, service, owner, binding):
        """Read one bound owner without creating it or executing cleanup.

        The caller supplies an already selected service. This method performs
        only SELECTs in one deferred read transaction. Missing ownership stays
        missing; it is never converted to an empty, successfully closed owner.
        The result is an observation, not permission to reuse an old boot lease.
        """
        view = cls.__new__(cls)
        view.service, view.store = service, service.store
        view.owner = _identifier(owner, "owner")
        if type(binding) is not dict or not binding:
            reject("E_HIA_OWNED_LEASE_ARGUMENT", "binding must be a nonempty owner-supplied object")
        _bind_transition(view, binding)
        view._guard()
        with view.store.lock:
            db = view.store.db
            if db.in_transaction:
                reject("E_HIA_OWNED_OBSERVATION_BUSY", "observation cannot share an active transaction")
            db.execute("BEGIN")
            try:
                tables = {row[0] for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name IN (?,?,?)",
                    (OWNERS, LEASES, CALLS)).fetchall()}
                if tables and tables != {OWNERS, LEASES, CALLS}:
                    reject("E_HIA_OWNED_LEASE_BINDING", "partial owner schema cannot prove cleanup")
                owner_row = (db.execute("SELECT * FROM " + OWNERS + " WHERE owner=?",
                                        (view.owner,)).fetchone() if tables else None)
                lease_rows = (db.execute("SELECT * FROM " + LEASES
                                         + " WHERE owner=? ORDER BY request_id",
                                         (view.owner,)).fetchall() if tables else [])
                call_rows = (db.execute("SELECT request_id,acquire_request_id,state FROM " + CALLS
                                        + " WHERE owner=? ORDER BY request_id",
                                        (view.owner,)).fetchall() if tables else [])
                if owner_row is None:
                    if lease_rows or call_rows:
                        reject("E_HIA_OWNED_LEASE_BINDING", "orphaned ownership records cannot prove cleanup")
                    result = {"owner": view.owner, "exists": False, "state": "missing",
                              "closed": False, "leases": [], "pending_invocations": [],
                              "completed_invocations": 0}
                else:
                    if owner_row["binding"] != view.binding:
                        reject("E_HIA_OWNED_LEASE_BINDING", "owner belongs to a different immutable session")
                    leases, seen, pending = [], set(), []
                    for row in lease_rows:
                        lease = decode_data(row["lease"])
                        released = decode_data(row["release_result"]) if row["release_result"] else None
                        if row["state"] == "released" and (
                                type(released) is not dict or released.get("released") is not True
                                or released.get("generation") != lease["generation"]):
                            reject("E_HIA_OWNED_LEASE_BINDING", "released lease lacks its retained generation receipt")
                        if row["state"] == "active" and released is not None:
                            reject("E_HIA_OWNED_LEASE_BINDING", "active lease has conflicting release evidence")
                        leases.append({"request_id": row["request_id"],
                                       "request": decode_data(row["request"]), "lease": lease,
                                       "state": row["state"], "release_result": released})
                        seen.add(row["request_id"])
                    active = {row["request_id"] for row in lease_rows if row["state"] == "active"}
                    for row in call_rows:
                        if row["acquire_request_id"] not in seen:
                            reject("E_HIA_OWNED_LEASE_BINDING", "call has no retained acquisition")
                        if row["state"] == "pending":
                            if row["acquire_request_id"] not in active:
                                reject("E_HIA_OWNED_LEASE_BINDING", "pending call belongs to a released lease")
                            pending.append({"request_id": row["request_id"],
                                            "acquire_request_id": row["acquire_request_id"]})
                    if owner_row["state"] == "closed" and (active or pending):
                        reject("E_HIA_OWNED_LEASE_BINDING", "closed owner retains active work")
                    result = {"owner": view.owner, "exists": True, "state": owner_row["state"],
                              "closed": owner_row["state"] == "closed" and not active and not pending,
                              "leases": leases, "pending_invocations": pending,
                              "completed_invocations": sum(row["state"] == "complete" for row in call_rows)}
                db.execute("COMMIT")
            except BaseException:
                db.execute("ROLLBACK")
                raise
        result["read_only"] = True
        result["native_execution_performed"] = False
        return _frozen(result)

    @classmethod
    def close_existing(cls, service, owner, binding, *, expected_acquisitions):
        """Resume only safe cleanup of an existing, explicitly bound owner.

        No constructor/schema initialization or missing-owner INSERT occurs.
        The ordinary close transaction rechecks the owner and every existing
        acquisition before fencing it. A missing or replaced owner is UNKNOWN
        to the caller, never a newly created empty cleanup success.
        """
        view = cls.__new__(cls)
        view.service, view.store = service, service.store
        view.owner = _identifier(owner, "owner")
        if type(binding) is not dict or not binding:
            reject("E_HIA_OWNED_LEASE_ARGUMENT", "binding must be a nonempty owner-supplied object")
        _bind_transition(view, binding)
        return view.close(expected_acquisitions=expected_acquisitions)
