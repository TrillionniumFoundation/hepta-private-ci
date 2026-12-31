"""Explicit active-head lease acquisition and its first native event.

An active snapshot creates a lease; later head changes never retarget it.
Receipts confer no external authority. Source-only draft; no execution yet.
"""
from dataclasses import dataclass
from pathlib import Path
import json

from ..native_owner_event_v1 import native_event as native

UPSTREAM_PROFILE_REF = "b4f42878a20de6822085c27014262e7e42d4ca0b"
NATIVE_SOURCE_SHA256 = "34021482f22fd303a009388f8487ec1c13a30ae4a3b8c83549fd847721d6f952"
LEASE_SCHEMA = "hepta.owner.explicit-active-cell-lease.v1"
CONSUMER_SCHEMA = "hepta.owner.explicit-active-cell-consumer.v1"
_LOADED_SOURCE_SHA256 = native.digest(Path(__file__).read_bytes())


def text_id(value):
    if type(value) is not str or not 1 <= len(value) <= 256 or "\0" in value:
        raise ValueError("bounded explicit cell/session identifier required")
    return value


def digest_id(value):
    if (type(value) is not str or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)):
        raise ValueError("exact lowercase content identity required")
    return value


@dataclass(frozen=True)
class ActiveCellLease:
    """A saved activation snapshot, not an action permission or a fresh head."""
    canonical_json: bytes

    def __post_init__(self):
        if type(self.canonical_json) is not bytes or len(self.canonical_json) > 16384:
            raise ValueError("bounded immutable lease bytes required")
        value = json.loads(self.canonical_json)
        if type(value) is not dict or native.canonical(value) != self.canonical_json:
            raise ValueError("canonical lease object required")

    @property
    def identity(self):
        return native.digest(self.canonical_json)

    def as_dict(self):
        return json.loads(self.canonical_json)


@dataclass(frozen=True)
class ActiveCellConsumption:
    """Original native receipt paired with its explicit active-lease record."""
    lease: ActiveCellLease
    native_receipt: native.NativeEventReceipt


class ActiveCellOwner(native.NativeEventOwner):
    """Add a guarded new lease; retain inherited Owner and native event APIs."""

    def __init__(self, path, *, native_backend=None, retention_tolerance=2e-6):
        self._pending_active_lease = None
        super().__init__(path, native=native_backend,
                         retention_tolerance=retention_tolerance)
        self._lease_binding = native.canonical(dict(
            schema=CONSUMER_SCHEMA, upstream_profile_ref=UPSTREAM_PROFILE_REF,
            source_sha256=_LOADED_SOURCE_SHA256,
            native_source_sha256=NATIVE_SOURCE_SHA256,
            source_binding_kind="trusted-process-file-binding",
            execution_attestation=False, model_adoption_authority=False,
            implicit_model_or_state_fallback=False,
        ))
        try:
            with self.transaction():
                self.db.execute("""
                    CREATE TABLE IF NOT EXISTS active_cell_leases_v1(
                      session TEXT PRIMARY KEY NOT NULL REFERENCES sessions(id),
                      payload BLOB NOT NULL, payload_sha TEXT NOT NULL)
                """)
                expected = [(0, "session", "TEXT", 1, None, 1),
                            (1, "payload", "BLOB", 1, None, 0),
                            (2, "payload_sha", "TEXT", 1, None, 0)]
                if self.db.execute("PRAGMA table_info(active_cell_leases_v1)").fetchall() != expected:
                    raise ValueError("active lease table schema mismatch")
                references = [(0, 0, "sessions", "session", "id",
                               "NO ACTION", "NO ACTION", "NONE")]
                if self.db.execute("PRAGMA foreign_key_list(active_cell_leases_v1)").fetchall() != references:
                    raise ValueError("active lease foreign key mismatch")
                self._source_guard()
        except BaseException:
            self.close()
            raise

    def _source_guard(self):
        super()._source_guard()
        if native.digest(Path(native.__file__).read_bytes()) != NATIVE_SOURCE_SHA256:
            raise ValueError("native event implementation changed")
        if native.digest(Path(__file__).read_bytes()) != _LOADED_SOURCE_SHA256:
            raise ValueError("active cell consumer source changed")

    def _cold_model(self, identity):
        item = self.db.execute(
            "SELECT core,payload,payload_sha,revoked FROM models WHERE id=?",
            (identity,)).fetchone()
        if item is None or item[3]:
            raise ValueError("unknown or revoked active model")
        if type(item[1]) is not bytes or native.digest(item[1]) != item[2]:
            raise ValueError("active model payload bytes changed")
        model = native.stem_module.Stem.loads(item[1])
        if (model.identity != identity or model.core_id != item[0]
                or model.runtime != self._runtime):
            raise ValueError("active model payload identity mismatch")
        return model, item[2]

    def _saved_lease(self, session):
        item = self.db.execute(
            "SELECT payload,payload_sha FROM active_cell_leases_v1 WHERE session=?",
            (session,)).fetchone()
        if item is None or type(item[0]) is not bytes or native.digest(item[0]) != item[1]:
            raise ValueError("missing or changed explicit active lease")
        return ActiveCellLease(item[0])

    def _check_lease(self, lease, row, model, state, payload_sha):
        item = lease.as_dict()
        expected_keys = {
            "schema", "consumer", "producer_identity", "session", "cell", "epoch",
            "model", "core", "runtime", "encoder", "backend", "contract",
            "exact_receipt", "model_payload_sha256", "parent_session",
            "start_cursor", "initial_state_sha256", "mode", "active_role",
        }
        if set(item) != expected_keys or item["schema"] != LEASE_SCHEMA:
            raise ValueError("explicit active lease schema mismatch")
        text_id(item["session"])
        text_id(item["cell"])
        for field in ("model", "core", "runtime", "model_payload_sha256",
                      "initial_state_sha256", "producer_identity"):
            digest_id(item[field])
        if (item["consumer"] != json.loads(self._lease_binding)
                or item["producer_identity"] != self.producer_identity):
            raise ValueError("active lease consumer/producer version mismatch")
        if (type(item["epoch"]) is not int or item["epoch"] < 0
                or type(item["start_cursor"]) is not int or item["start_cursor"] < 0):
            raise ValueError("exact nonnegative lease epoch/frontier required")
        expected = dict(cell=row[0], epoch=row[1], model=model.identity,
                        core=model.core_id, runtime=model.runtime,
                        encoder=model.encoder, backend=model.backend,
                        contract=model.contract, exact_receipt=model.exact_receipt,
                        model_payload_sha256=payload_sha)
        if any(item[key] != value for key, value in expected.items()):
            raise ValueError("saved lease/session model contract mismatch")
        parent = self.db.execute(
            "SELECT parent_session,start_cursor FROM sessions WHERE id=?",
            (item["session"],)).fetchone()
        if parent != (item["parent_session"], item["start_cursor"]):
            raise ValueError("saved lease session origin mismatch")
        if item["parent_session"] is None:
            if item["mode"] != "initial" or item["start_cursor"] != 0:
                raise ValueError("initial lease frontier mismatch")
        elif item["mode"] != "continue-identical-core-contract":
            raise ValueError("continuation lease mode mismatch")
        else:
            text_id(item["parent_session"])
        if state.cursor < item["start_cursor"]:
            raise ValueError("lease frontier moved backwards")
        if state.cursor == item["start_cursor"]:
            if row[5] != item["initial_state_sha256"]:
                raise ValueError("initial active lease state changed")
        else:
            saved = self.db.execute(
                "SELECT payload,payload_sha FROM native_events_v1 WHERE session=? AND seq=?",
                (item["session"], item["start_cursor"])).fetchone()
            if (saved is None or type(saved[0]) is not bytes
                    or len(saved[0]) > native.MAX_RECEIPT_BYTES
                    or native.digest(saved[0]) != saved[1]):
                raise ValueError("first native event provenance unavailable")
            event = json.loads(saved[0])
            if (event["event"]["session"] != item["session"]
                    or event["event"]["sequence"] != item["start_cursor"]
                    or event["before"]["state_sha256"] != item["initial_state_sha256"]):
                raise ValueError("first native event initial frontier mismatch")
        return item

    def _cold_session(self, session):
        result = super()._cold_session(session)
        if self._pending_active_lease is not None:
            lease = self._pending_active_lease
            if lease.as_dict().get("session") != session:
                raise ValueError("different session from explicit active lease")
            saved = self._saved_lease(session)
            if saved.canonical_json != lease.canonical_json:
                raise ValueError("lease differs from the committed active snapshot")
            self._check_lease(lease, *result)
        return result

    def open_active(self, cell, new_session, *, expected_epoch, expected_model,
                    source_session=None):
        """CAS the active snapshot and create an explicit initial or continued lease."""
        text_id(cell)
        text_id(new_session)
        digest_id(expected_model)
        if type(expected_epoch) is not int or expected_epoch < 0:
            raise ValueError("explicit nonnegative expected active epoch required")
        if source_session is not None:
            text_id(source_session)
            if source_session == new_session:
                raise ValueError("new session must differ from its source")
        if self._pending_active_lease is not None or self.db.in_transaction:
            raise ValueError("reentrant active lease operation")
        self._source_guard()
        with self.transaction():
            active = self.active(cell)
            if (active["epoch"], active["model"]) != (expected_epoch, expected_model):
                raise ValueError("stale expected active head")
            model, payload_sha = self._cold_model(active["model"])
            if source_session is None:
                state = model.initial()
                mode = "initial"
            else:
                source_row, source_model, state, _ = super()._cold_session(source_session)
                if source_row[0] != cell:
                    raise ValueError("source session belongs to a different cell")
                if (source_model.core_id != model.core_id
                        or source_model.contract != model.contract):
                    raise ValueError("explicit replay required for changed core or contract")
                model.validate_state(state)
                mode = "continue-identical-core-contract"
            self._create_session(new_session, cell, active["epoch"], model.identity,
                                 state, origin=source_session)
            row, checked_model, current, checked_payload = super()._cold_session(new_session)
            if checked_payload != payload_sha or checked_model.identity != model.identity:
                raise ValueError("created lease active payload changed")
            item = dict(
                schema=LEASE_SCHEMA, consumer=json.loads(self._lease_binding),
                producer_identity=self.producer_identity, session=new_session,
                cell=cell, epoch=active["epoch"], model=model.identity,
                core=model.core_id, runtime=model.runtime, encoder=model.encoder,
                backend=model.backend, contract=model.contract,
                exact_receipt=model.exact_receipt, model_payload_sha256=payload_sha,
                parent_session=source_session, start_cursor=current.cursor,
                initial_state_sha256=row[5], mode=mode, active_role=active["role"],
            )
            lease = ActiveCellLease(native.canonical(item))
            self._check_lease(lease, row, checked_model, current, checked_payload)
            self.db.execute("INSERT INTO active_cell_leases_v1 VALUES(?,?,?)",
                            (new_session, lease.canonical_json, lease.identity))
            self._source_guard()
        return lease

    def restore_lease(self, session):
        """Read the saved lease after reopen; never select a newer active head."""
        text_id(session)
        if self._pending_active_lease is not None or self.db.in_transaction:
            raise ValueError("reentrant active lease restoration")
        self._source_guard()
        with self.transaction():
            lease = self._saved_lease(session)
            if lease.as_dict().get("session") != session:
                raise ValueError("saved lease session identity mismatch")
            self._check_lease(lease, *super()._cold_session(session))
            self._source_guard()
        return lease

    def consume_first(self, lease, event):
        """Consume that lease's first event with guards inside the native transaction."""
        if type(lease) is not ActiveCellLease or type(event) is not native.Numeric32Event:
            raise TypeError("explicit ActiveCellLease and Numeric32Event required")
        if self._pending_active_lease is not None or self.db.in_transaction:
            raise ValueError("reentrant active lease consumption")
        item = lease.as_dict()
        session, sequence = item.get("session"), item.get("start_cursor")
        text_id(session)
        if type(sequence) is not int or sequence < 0:
            raise ValueError("explicit first lease frontier required")
        self._source_guard()
        self._pending_active_lease = lease
        try:
            receipt = super().step_event(session, sequence, event)
        finally:
            self._pending_active_lease = None
        return ActiveCellConsumption(lease, receipt)
