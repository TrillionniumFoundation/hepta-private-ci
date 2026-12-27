"""Immutable common identities and finite F64 packets for the staged KL kernel.

Packet digests bind bytes; they are not signatures or proofs of honest owners.
No network transport, model loading, optimizer, or implicit source replacement.
"""
from dataclasses import dataclass
import base64
import hashlib
import json
from pathlib import Path

import numpy as np

SCHEMA = "pft.functional-kl-distributed.v1"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()



def preserve_diagnostics(value):
    """Keep rejected nonfinite report values as explicit markers, never as acceptance."""
    paths = []

    def visit(item, path):
        if item is None or isinstance(item, (str, bool)):
            return item
        if isinstance(item, np.bool_):
            return bool(item)
        if isinstance(item, (int, np.integer)):
            return int(item)
        if isinstance(item, (float, np.floating)):
            number = float(item)
            if not np.isfinite(number):
                paths.append(path)
                return {"nonfinite_numeric_diagnostic": repr(number)}
            return number
        if isinstance(item, np.ndarray):
            return visit(item.tolist(), path)
        if isinstance(item, (list, tuple)):
            return [visit(child, path + "[" + str(i) + "]") for i, child in enumerate(item)]
        if isinstance(item, dict) and all(isinstance(key, str) for key in item):
            return {key: visit(child, path + "." + key) for key, child in item.items()}
        raise TypeError("unserializable solver diagnostic at " + path)

    return visit(value, "$"), paths


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def file_digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def scalar(value, name, *, positive=False, nonnegative=False):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.integer, np.floating)):
        raise ValueError(name + ": finite real scalar required")
    result = float(value)
    if not np.isfinite(result) or (positive and result <= 0) or (nonnegative and result < 0):
        raise ValueError(name + ": invalid scalar")
    return result


def matrix(value, name, shape=None):
    raw = np.asarray(value)
    if raw.ndim != 2 or raw.dtype.kind not in "fiu":
        raise ValueError(name + ": real matrix required")
    result = np.array(raw, dtype="<f8", order="C", copy=True)
    if (shape is not None and result.shape != tuple(shape)) or not np.isfinite(result).all():
        raise ValueError(name + ": dimensions or finite-value contract differs")
    return result


def readonly(value):
    result = np.array(value, copy=True)
    result.flags.writeable = False
    return result


def array_identity(value):
    a = matrix(value, "array identity")
    return {"shape": list(a.shape), "dtype": "<f8", "sha256": hashlib.sha256(a.tobytes()).hexdigest()}


def encode(value):
    a = matrix(value, "encoded matrix")
    return {**array_identity(a), "data_base64": base64.b64encode(a.tobytes()).decode("ascii")}


def decode(packet, shape, name):
    if not isinstance(packet, dict) or set(packet) != {"shape", "dtype", "sha256", "data_base64"}:
        raise ValueError(name + ": exact encoded matrix fields required")
    if packet["shape"] != list(shape) or packet["dtype"] != "<f8":
        raise ValueError(name + ": encoded dimensions or dtype differs")
    raw = base64.b64decode(packet["data_base64"], validate=True)
    if len(raw) != 8 * int(np.prod(shape)) or hashlib.sha256(raw).hexdigest() != packet["sha256"]:
        raise ValueError(name + ": encoded byte length or hash differs")
    return matrix(np.frombuffer(raw, dtype="<f8").reshape(shape), name, shape)


def integer_vector(value, name):
    raw = np.asarray(value)
    if raw.ndim != 1 or raw.dtype.kind not in "iu":
        raise ValueError(name + ": integer vector required")
    return np.array(raw, dtype=np.int64, copy=True)


def shard_descriptor(owner_id, start, hidden, calibration, protection, metric):
    h, r = matrix(hidden, "H"), matrix(calibration, "R")
    p, q = matrix(protection, "P"), matrix(metric, "Q")
    if not h.shape[1] or r.shape[1] != h.shape[1] or p.shape[1] != h.shape[1] or q.shape != (h.shape[1], h.shape[1]):
        raise ValueError("shard widths differ")
    if type(start) is not int or start < 0 or not isinstance(owner_id, str) or not owner_id:
        raise ValueError("invalid owner identity or column start")
    fields = {name: array_identity(a) for name, a in (("H", h), ("R", r), ("P", p), ("Q", q))}
    return {"owner_id": owner_id, "feature_columns": [start, start + h.shape[1]],
            "arrays": fields, "input_sha256": digest(fields)}


@dataclass(frozen=True)
class SharedProblem:
    identity_json: str
    identity_sha256: str
    target_logits: np.ndarray
    calibration_logits: np.ndarray
    targets: np.ndarray
    writable: np.ndarray

    @property
    def identity(self):
        return json.loads(self.identity_json)

    @property
    def owner_order(self):
        return tuple(row["owner_id"] for row in self.identity["owners"])

    @property
    def target_rows(self):
        return len(self.targets)

    @property
    def calibration_rows(self):
        return len(self.calibration_logits)

    @property
    def protection_rows(self):
        return len(self.identity["protection_row_ids"])

    @property
    def width(self):
        return self.identity["owners"][-1]["feature_columns"][1]

    @property
    def joint_rows(self):
        return self.target_rows + self.calibration_rows

    @property
    def columns(self):
        return len(self.writable)

    @property
    def kappa(self):
        return self.identity["kappa"]

    @property
    def rho(self):
        return self.identity["rho"]

    def descriptor(self, owner_id):
        rows = [row for row in self.identity["owners"] if row["owner_id"] == owner_id]
        if len(rows) != 1:
            raise ValueError("unknown owner")
        return rows[0]

    def recheck(self):
        body = self.identity
        if digest(body) != self.identity_sha256:
            raise ValueError("shared identity changed")
        if array_identity(self.target_logits) != body["target_logits"]:
            raise ValueError("target baseline bytes changed")
        if array_identity(self.calibration_logits) != body["calibration_logits"]:
            raise ValueError("calibration baseline bytes changed")
        if self.targets.tolist() != body["targets"] or self.writable.tolist() != body["writable"]:
            raise ValueError("shared integer vectors changed")


def make_shared(target_logits, calibration_logits, targets, writable, owners, *,
                kappa, rho, parent_model_id, feature_basis_id, vocabulary_id,
                target_row_ids, calibration_row_ids, protection_row_ids,
                owner_source_sha256, coordinator_source_sha256):
    z, zc = matrix(target_logits, "target logits"), matrix(calibration_logits, "calibration logits")
    y, s = integer_vector(targets, "targets"), integer_vector(writable, "writable")
    if (not len(z) or not len(zc) or z.shape[1] < 2 or zc.shape[1] != z.shape[1]
            or y.shape != (len(z),) or not 0 < len(s) < z.shape[1]
            or len(set(s.tolist())) != len(s) or np.any(s < 0) or np.any(s >= z.shape[1])
            or np.any(y < 0) or np.any(y >= z.shape[1]) or not set(y.tolist()).issubset(set(s.tolist()))):
        raise ValueError("complete vocabulary, rows, targets or proper writable subset differs")
    kap, probability = scalar(kappa, "kappa", nonnegative=True), scalar(rho, "rho", positive=True)
    if probability >= 1:
        raise ValueError("rho must be below one")
    for name, ids, expected in (("target", target_row_ids, len(z)), ("calibration", calibration_row_ids, len(zc))):
        if len(ids) != expected or len(set(ids)) != expected or any(not isinstance(x, str) or not x for x in ids):
            raise ValueError(name + " row identities differ")
    if len(set(protection_row_ids)) != len(protection_row_ids) or any(not isinstance(x, str) or not x for x in protection_row_ids):
        raise ValueError("protection row identities differ")
    for value in (parent_model_id, feature_basis_id, vocabulary_id):
        if not isinstance(value, str) or not value:
            raise ValueError("common parent/basis/vocabulary identity required")
    for value in (owner_source_sha256, coordinator_source_sha256):
        if not isinstance(value, str) or len(value) != 64 or any(x not in "0123456789abcdef" for x in value):
            raise ValueError("source SHA256 required")
    registry = json.loads(canonical(owners))
    if not registry or len({r["owner_id"] for r in registry}) != len(registry):
        raise ValueError("nonempty unique owner registry required")
    end = 0
    for row in registry:
        begin, stop = row["feature_columns"]
        if type(begin) is not int or type(stop) is not int or begin != end or stop <= begin:
            raise ValueError("owner columns must cover one contiguous nonoverlapping partition")
        end = stop
        d = stop - begin
        for name, shape in (("H", [len(z), d]), ("R", [len(zc), d]),
                            ("P", [len(protection_row_ids), d]), ("Q", [d, d])):
            if row["arrays"][name]["shape"] != shape or row["arrays"][name]["dtype"] != "<f8":
                raise ValueError("registered owner array shape differs")
        if row["input_sha256"] != digest(row["arrays"]):
            raise ValueError("registered shard digest differs")
    body = {"schema": SCHEMA, "parent_model_id": parent_model_id, "feature_basis_id": feature_basis_id,
            "vocabulary_id": vocabulary_id, "target_row_ids": list(target_row_ids),
            "calibration_row_ids": list(calibration_row_ids), "protection_row_ids": list(protection_row_ids),
            "target_logits": array_identity(z), "calibration_logits": array_identity(zc),
            "targets": y.tolist(), "writable": s.tolist(), "kappa": kap, "rho": probability,
            "calibration_direction": "mean KL(parent || updated)", "owners": registry,
            "owner_source_sha256": owner_source_sha256, "coordinator_source_sha256": coordinator_source_sha256}
    return SharedProblem(canonical(body).decode(), digest(body), readonly(z), readonly(zc), readonly(y), readonly(s))


def seal(body):
    copied = json.loads(canonical(body))
    return {"body": copied, "sha256": digest(copied)}


def packet_body(packet, shared, kind, owner_id, phase):
    shared.recheck()
    if (not isinstance(packet, dict) or set(packet) != {"body", "sha256"}
            or not isinstance(packet["body"], dict) or digest(packet["body"]) != packet["sha256"]):
        raise ValueError("packet digest mismatch")
    b = packet["body"]
    source_key = "coordinator_source_sha256" if kind == "request" else "owner_source_sha256"
    expected = {"schema": SCHEMA, "problem_sha256": shared.identity_sha256, "kind": kind,
                "owner_id": owner_id, "phase": phase,
                "source_sha256": shared.identity[source_key],
                "input_sha256": shared.descriptor(owner_id)["input_sha256"]}
    if any(b.get(k) != v for k, v in expected.items()):
        raise ValueError("shared row/model/source/owner/phase identity mismatch")
    return b


def request(shared, owner_id, phase, previous_receipt, payload):
    if type(phase) is not int or phase not in (1, 2, 3, 4):
        raise ValueError("registered owner phase required")
    return seal({"schema": SCHEMA, "kind": "request", "problem_sha256": shared.identity_sha256,
                 "source_sha256": shared.identity["coordinator_source_sha256"],
                 "owner_id": owner_id, "phase": phase,
                 "input_sha256": shared.descriptor(owner_id)["input_sha256"],
                 "previous_receipt_sha256": previous_receipt, "payload": payload})


def result(shared, owner_id, phase, request_packet, previous_receipt, payload):
    packet_body(request_packet, shared, "request", owner_id, phase)
    return seal({"schema": SCHEMA, "kind": "result", "problem_sha256": shared.identity_sha256,
                 "source_sha256": shared.identity["owner_source_sha256"],
                 "owner_id": owner_id, "phase": phase,
                 "input_sha256": shared.descriptor(owner_id)["input_sha256"],
                 "request_sha256": request_packet["sha256"], "previous_receipt_sha256": previous_receipt,
                 "complete": True, "payload": payload})


def ordered_results(shared, packets, requests, phase, previous=None):
    if not isinstance(packets, (list, tuple)) or not isinstance(requests, dict):
        raise ValueError('ordered result list and owner request mapping required')
    if previous is not None and not isinstance(previous, dict):
        raise ValueError('previous receipts must be an owner mapping')
    if len(packets) != len(shared.owner_order) or len(requests) != len(shared.owner_order):
        raise ValueError("exactly one result and request per registered owner required")
    by_id = {}
    for packet in packets:
        if not isinstance(packet, dict) or not isinstance(packet.get('body'), dict):
            raise ValueError('malformed owner result packet')
        owner = packet.get("body", {}).get("owner_id")
        if owner not in shared.owner_order or owner in by_id:
            raise ValueError("missing, duplicate or unregistered owner")
        b = packet_body(packet, shared, "result", owner, phase)
        req = requests[owner]
        qb = packet_body(req, shared, "request", owner, phase)
        prior = None if previous is None else previous[owner]["sha256"]
        if (b.get("complete") is not True or b.get("request_sha256") != req["sha256"]
                or b.get("previous_receipt_sha256") != prior or qb.get("previous_receipt_sha256") != prior):
            raise ValueError("request/result/predecessor chain mismatch")
        by_id[owner] = packet
    if set(by_id) != set(shared.owner_order) or set(requests) != set(shared.owner_order):
        raise ValueError("incomplete owner registry")
    return tuple(by_id[owner] for owner in shared.owner_order)
