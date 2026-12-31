"""Versioned native Stem event receipts; no historical-field or action adoption.

The inherited Owner.step stays byte-for-byte upstream behavior. step_event is
an explicit additional API with its own types and a transactional side table.
Source digests bind this trusted process's files, not machine attestation.
"""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import struct

import numpy as np

from ...leased_stem_20261230 import model as stem_module
from ...leased_stem_20261230 import owner as owner_module

OWNER_SOURCE_SHA256 = "12e4e8d9ec0290c92b10179a89e8d7d2d5911aa23ce01d8e035443464b3005bd"
MODEL_SOURCE_SHA256 = "886f48b9295c16763c3c0e8caa8dd3df5caf86171bf16a3cfc2c595787d9f9b1"
SOURCE_REF = "ce74c9f0c8a7d09748f91271f39b8fe4f5457853"
RECEIPT_SCHEMA = "hepta.owner.native-event-receipt.v1"
FEATURE_SCHEMA = "hepta.stem.hidden-theta-receipt-bias.v1"
INPUT_SCHEMA = "hepta.owner.immutable-numeric32-event.v1"
MAX_RECEIPT_BYTES = 2 * 1024 * 1024


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def feature_order(width):
    return (["hidden_" + str(i) for i in range(width)]
            + ["theta_" + str(i) for i in range(4)]
            + ["receipt", "unknown_receipt", "bias"])


@dataclass(frozen=True)
class Numeric32Event:
    """An immutable software input, not a task observation or a receipt."""
    values_f64le: bytes
    elapsed_f64le: bytes

    def __post_init__(self):
        if (type(self.values_f64le) is not bytes or len(self.values_f64le) != 256
                or type(self.elapsed_f64le) is not bytes or len(self.elapsed_f64le) != 8):
            raise ValueError("exact numeric32 and elapsed byte layouts required")
        x = np.frombuffer(self.values_f64le, dtype="<f8")
        elapsed = struct.unpack("<d", self.elapsed_f64le)[0]
        if not np.isfinite(x).all() or np.max(abs(x)) > 1:
            raise ValueError("finite numeric32 in [-1,1] required")
        if not np.isfinite(elapsed) or not 0 <= elapsed <= 1e6:
            raise ValueError("finite elapsed in [0,1e6] required")
        if elapsed == 0 and self.elapsed_f64le != struct.pack("<d", 0.):
            raise ValueError("elapsed zero must use canonical positive zero")

    @classmethod
    def from_values(cls, values, *, elapsed=1.):
        if np.iscomplexobj(values):
            raise ValueError("real numeric32 required")
        x = np.asarray(values, dtype="<f8")
        if x.shape != (32,):
            raise ValueError("numeric32 shape required")
        if isinstance(elapsed, (bool, np.bool_)) or np.iscomplexobj(elapsed):
            raise ValueError("real elapsed required")
        elapsed = float(elapsed)
        if elapsed == 0:
            elapsed = 0.
        return cls(x.tobytes(order="C"), struct.pack("<d", elapsed))

    @property
    def values(self):
        return np.frombuffer(self.values_f64le, dtype="<f8")

    @property
    def elapsed(self):
        return struct.unpack("<d", self.elapsed_f64le)[0]

    @property
    def request_sha256(self):
        return digest(self.values_f64le
                      + str(((32,), float(self.elapsed))).encode())


@dataclass(frozen=True)
class NativeEventReceipt:
    """A committed historical fact, never an action authorization or numeric32."""
    canonical_json: bytes

    @property
    def sha256(self):
        return digest(self.canonical_json)

    def as_dict(self):
        return json.loads(self.canonical_json)

    def feature_vector(self):
        item = self.as_dict()["features"]
        return np.frombuffer(bytes.fromhex(item["f64le_hex"]), dtype="<f8")


class NativeEventOwner(owner_module.Owner):
    """Explicit local extension; all original Owner methods remain inherited."""

    def __init__(self, path, *, native=None, retention_tolerance=2e-6):
        self._source_paths = (
            (Path(owner_module.__file__).resolve(), OWNER_SOURCE_SHA256),
            (Path(stem_module.__file__).resolve(), MODEL_SOURCE_SHA256),
            (Path(__file__).resolve(), digest(Path(__file__).read_bytes())),
        )
        for file, expected in self._source_paths:
            if digest(file.read_bytes()) != expected:
                raise ValueError("native producer source version mismatch")
        self._runtime = stem_module.runtime_id()
        self._binding = canonical(dict(
            schema=RECEIPT_SCHEMA, feature_schema=FEATURE_SCHEMA,
            source_ref=SOURCE_REF, owner_sha256=OWNER_SOURCE_SHA256,
            stem_sha256=MODEL_SOURCE_SHA256,
            producer_sha256=self._source_paths[-1][1], stem_runtime=self._runtime,
            source_binding_kind="trusted-process-file-binding",
            execution_attestation=False, historical_field_adoption=False,
        ))
        super().__init__(path, native=native,
                         retention_tolerance=retention_tolerance)
        try:
            with self.transaction():
                self.db.execute("""
                    CREATE TABLE IF NOT EXISTS native_events_v1(
                      session TEXT NOT NULL, seq INTEGER NOT NULL,
                      payload BLOB NOT NULL, payload_sha TEXT NOT NULL,
                      PRIMARY KEY(session,seq),
                      FOREIGN KEY(session,seq) REFERENCES events(session,seq))
                """)
                columns = self.db.execute(
                    "PRAGMA table_info(native_events_v1)").fetchall()
                expected = [(0, "session", "TEXT", 1, None, 1),
                            (1, "seq", "INTEGER", 1, None, 2),
                            (2, "payload", "BLOB", 1, None, 0),
                            (3, "payload_sha", "TEXT", 1, None, 0)]
                if columns != expected:
                    raise ValueError("native receipt table schema mismatch")
                references = self.db.execute(
                    "PRAGMA foreign_key_list(native_events_v1)").fetchall()
                expected_references = [
                    (0, 0, "events", "session", "session", "NO ACTION", "NO ACTION", "NONE"),
                    (0, 1, "events", "seq", "seq", "NO ACTION", "NO ACTION", "NONE"),
                ]
                if references != expected_references:
                    raise ValueError("native receipt event foreign key mismatch")
                self._source_guard()
        except BaseException:
            self.close()
            raise

    @property
    def producer_identity(self):
        return digest(self._binding)

    def _source_guard(self):
        for file, expected in self._source_paths:
            if digest(file.read_bytes()) != expected:
                raise ValueError("native producer source changed")
        if stem_module.runtime_id() != self._runtime:
            raise ValueError("native producer Stem runtime changed")

    def _cold_session(self, session):
        row, _, state = self._session(session)
        item = self.db.execute(
            "SELECT core,payload,payload_sha,revoked FROM models WHERE id=?",
            (row[2],)).fetchone()
        if item is None or item[3]:
            raise ValueError("unknown or revoked model")
        if type(item[1]) is not bytes or digest(item[1]) != item[2]:
            raise ValueError("current model payload bytes changed")
        model = stem_module.Stem.loads(item[1])
        if (model.identity != row[2] or model.core_id != item[0]
                or model.runtime != self._runtime):
            raise ValueError("current model payload identity mismatch")
        model.validate_state(state)
        return row, model, state, item[2]

    def _decode_receipt(self, raw, expected_sha, row, model, payload_sha,
                        session, sequence, event, result):
        if (type(raw) is not bytes or len(raw) > MAX_RECEIPT_BYTES
                or digest(raw) != expected_sha):
            raise ValueError("native receipt bytes changed")
        item = json.loads(raw)
        expected_keys = {"schema", "producer_identity", "producer", "input",
                         "event", "lease", "features", "result", "before", "after"}
        if set(item) != expected_keys or canonical(item) != raw:
            raise ValueError("canonical native receipt schema required")
        if (item["schema"] != RECEIPT_SCHEMA
                or item["producer_identity"] != self.producer_identity
                or item["producer"] != json.loads(self._binding)):
            raise ValueError("native receipt producer identity mismatch")
        if item["input"] != dict(schema=INPUT_SCHEMA, dtype="<f8", shape=[32],
                                f64le_hex=event.values_f64le.hex()):
            raise ValueError("native receipt input mismatch")
        result_keys = {"session", "sequence", "epoch", "model", "core", "values"}
        if (set(result) != result_keys or result["session"] != session
                or result["sequence"] != sequence or result["epoch"] != row[1]
                or result["model"] != model.identity
                or result["core"] != model.core_id):
            raise ValueError("original result event/lease identity mismatch")
        if item["event"] != dict(session=session, sequence=sequence,
                                request_sha256=event.request_sha256,
                                elapsed_f64le_hex=event.elapsed_f64le.hex()):
            raise ValueError("native receipt event mismatch")
        lease = dict(cell=row[0], epoch=row[1], model=model.identity,
                     core=model.core_id, runtime=model.runtime,
                     encoder=model.encoder, backend=model.backend,
                     contract=model.contract, exact_receipt=model.exact_receipt,
                     model_payload_sha256=payload_sha)
        if item["lease"] != lease or item["result"] != result:
            raise ValueError("native receipt lease/result mismatch")
        width = model.config.width
        feature = item["features"]
        if (set(feature) != {"schema", "dtype", "shape", "order", "f64le_hex"}
                or feature["schema"] != FEATURE_SCHEMA
                or feature["dtype"] != "<f8"
                or feature["shape"] != [width + 7]
                or feature["order"] != feature_order(width)):
            raise ValueError("native feature contract mismatch")
        feature_raw = bytes.fromhex(feature["f64le_hex"])
        if (len(feature_raw) != 8*(width+7)
                or not np.isfinite(np.frombuffer(feature_raw, dtype="<f8")).all()):
            raise ValueError("finite complete native features required")
        states = []
        for which in ("before", "after"):
            part = item[which]
            if set(part) != {"state_npz_hex", "state_sha256"}:
                raise ValueError("complete state receipt required")
            state_raw = bytes.fromhex(part["state_npz_hex"])
            if digest(state_raw) != part["state_sha256"]:
                raise ValueError("native receipt state bytes changed")
            state = owner_module.decode_state(state_raw)
            model.validate_state(state)
            states.append(state)
        before, after = states
        if (before.cursor != sequence or after.cursor != sequence + 1
                or after.physical_time != before.physical_time + event.elapsed):
            raise ValueError("native receipt event frontier mismatch")
        receipt, cursor = before.receipt, before.receipt_cursor
        if model.exact_receipt and event.values[0] != 0:
            receipt, cursor = int(event.values[0]), sequence
        if (after.receipt, after.receipt_cursor) != (receipt, cursor):
            raise ValueError("native receipt memory frontier mismatch")
        values = np.asarray(result["values"], dtype="<f8")
        if values.shape != (28,) or not np.isfinite(values).all():
            raise ValueError("finite original family/action values required")
        return NativeEventReceipt(raw)

    def step_event(self, session, sequence, event):
        """Commit exactly one original Stem call or return the matching receipt.

        A historical original event without native provenance is rejected.
        No inference is reconstructed for an already committed original event.
        """
        if type(event) is not Numeric32Event:
            raise TypeError("explicit immutable Numeric32Event required")
        if (type(session) is not str or not session
                or type(sequence) is not int or sequence < 0):
            raise ValueError("explicit session and nonnegative sequence required")
        self._source_guard()
        request = event.request_sha256
        with self.transaction():
            row, model, state, payload_sha = self._cold_session(session)
            previous = self.db.execute(
                "SELECT input_sha,result,input,elapsed FROM events "
                "WHERE session=? AND seq=?", (session, sequence)).fetchone()
            saved = self.db.execute(
                "SELECT payload,payload_sha FROM native_events_v1 "
                "WHERE session=? AND seq=?", (session, sequence)).fetchone()
            if previous is not None:
                if (previous[0] != request or previous[2] != event.values_f64le
                        or previous[3] != event.elapsed):
                    raise ValueError("same event index with different input")
                if saved is None:
                    raise ValueError("original event has no native receipt provenance")
                result = json.loads(previous[1])
                receipt = self._decode_receipt(
                    saved[0], saved[1], row, model, payload_sha,
                    session, sequence, event, result)
                self._source_guard()
                return receipt
            if saved is not None:
                raise ValueError("native receipt has no original event")
            if sequence != state.cursor:
                raise ValueError("out-of-order event")
            values, updated, features = model.step(
                event.values, state, elapsed=event.elapsed, native=self.native)
            if (features.shape != (model.config.width+7,)
                    or features.dtype != np.dtype("<f8")
                    or not np.isfinite(features).all()):
                raise ValueError("original Stem returned invalid native features")
            result = dict(session=session, sequence=sequence, epoch=row[1],
                          model=model.identity, core=model.core_id,
                          values=values.tolist())
            after_raw = owner_module.encode_state(updated)
            item = dict(
                schema=RECEIPT_SCHEMA, producer_identity=self.producer_identity,
                producer=json.loads(self._binding),
                input=dict(schema=INPUT_SCHEMA, dtype="<f8", shape=[32],
                           f64le_hex=event.values_f64le.hex()),
                event=dict(session=session, sequence=sequence,
                           request_sha256=request,
                           elapsed_f64le_hex=event.elapsed_f64le.hex()),
                lease=dict(cell=row[0], epoch=row[1], model=model.identity,
                           core=model.core_id, runtime=model.runtime,
                           encoder=model.encoder, backend=model.backend,
                           contract=model.contract,
                           exact_receipt=model.exact_receipt,
                           model_payload_sha256=payload_sha),
                features=dict(schema=FEATURE_SCHEMA, dtype="<f8",
                              shape=[model.config.width+7],
                              order=feature_order(model.config.width),
                              f64le_hex=features.tobytes().hex()),
                result=result,
                before=dict(state_npz_hex=row[4].hex(), state_sha256=row[5]),
                after=dict(state_npz_hex=after_raw.hex(),
                           state_sha256=digest(after_raw)),
            )
            raw = canonical(item)
            receipt = self._decode_receipt(
                raw, digest(raw), row, model, payload_sha,
                session, sequence, event, result)
            encoded = json.dumps(result, sort_keys=True, allow_nan=False)
            self.db.execute("INSERT INTO events VALUES(?,?,?,?,?,?)",
                            (session, sequence, request, encoded,
                             event.values_f64le, event.elapsed))
            self.db.execute(
                "UPDATE sessions SET cursor=?,state=?,state_sha=? WHERE id=?",
                (updated.cursor, after_raw, digest(after_raw), session))
            self.db.execute("INSERT INTO native_events_v1 VALUES(?,?,?,?)",
                            (session, sequence, raw, digest(raw)))
            self._source_guard()
        return receipt
