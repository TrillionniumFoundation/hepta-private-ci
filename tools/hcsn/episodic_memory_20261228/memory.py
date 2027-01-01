"""Directly assigned exact-key F32 memory, with no learned semantic encoder.

Keys select rows through matrix association and exact equality. Values come
from a one-hot matrix readout. Independently supplied source frontiers have
shape {source_id: {"source_revision": str_or_int, "source_digest": sha256_hex}}.
"""

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np


WIDTH = 32
MAX_ENTRIES = 4096
FORMAT = "hcsn.exact-key-memory.v1"
F32 = np.dtype("<f4")


class PreconditionFailed(ValueError):
    """The requested parent generation or digest is no longer current."""


def _identifier(value, name):
    if not isinstance(value, str) or not value or len(value) > 512:
        raise ValueError(f"{name} must be a nonempty string of at most 512 characters")
    return value


def _digest(value, name):
    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(c not in "0123456789abcdef" for c in value)
    ):
        raise ValueError(f"{name} must be a lowercase SHA-256 hex digest")
    return value


def _integer(value, name, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value


def _time(value, name):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite nonnegative Unix timestamp")
    return value


def _array(value, shape, name):
    if not isinstance(value, np.ndarray) or value.dtype != F32 or value.shape != shape:
        raise ValueError(f"{name} must have dtype <f4 and shape {shape}")
    if not np.isfinite(value).all() or np.any(np.abs(value) > 1):
        raise ValueError(f"{name} must contain finite values in [-1, 1]")
    # A bytes owner prevents re-enabling writes through ndarray.setflags.
    return np.frombuffer(value.tobytes(order="C"), dtype=F32).reshape(shape)


def _json(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field: {key}")
        result[key] = value
    return result


@dataclass(frozen=True)
class MemoryRecord:
    """Provenance and lifecycle of exactly one K/V row."""

    memory_id: str
    scope_id: str
    source_id: str
    source_revision: str | int
    source_digest: str
    expires_at: int | float | None = None
    revoked: bool = False
    revision: int = 1

    def __post_init__(self):
        for name in ("memory_id", "scope_id", "source_id"):
            _identifier(getattr(self, name), name)
        if type(self.source_revision) is int:
            _integer(self.source_revision, "source_revision")
        else:
            _identifier(self.source_revision, "source_revision")
        _digest(self.source_digest, "source_digest")
        if self.expires_at is not None:
            _time(self.expires_at, "expires_at")
        if type(self.revoked) is not bool:
            raise ValueError("revoked must be bool")
        _integer(self.revision, "revision", 1)


@dataclass(frozen=True, eq=False)
class MemoryBank:
    """Immutable K/V matrices and metadata, bound by one canonical digest."""

    K: np.ndarray
    V: np.ndarray
    metadata: tuple[MemoryRecord, ...]
    generation: int = 0
    parent_digest: str | None = None
    digest: str = ""

    def __post_init__(self):
        _integer(self.generation, "generation")
        records = tuple(self.metadata)
        if len(records) > MAX_ENTRIES:
            raise ValueError(f"bank exceeds {MAX_ENTRIES} entries")
        if any(not isinstance(r, MemoryRecord) for r in records):
            raise ValueError("metadata must contain MemoryRecord instances")
        if len({r.memory_id for r in records}) != len(records):
            raise ValueError("memory_id must be globally unique within a bank")
        if self.generation == 0:
            if records or self.parent_digest is not None:
                raise ValueError("generation zero must be empty with no parent")
        else:
            _digest(self.parent_digest, "parent_digest")
        if any(r.revision > self.generation for r in records):
            raise ValueError("row revision cannot exceed bank generation")
        keys = _array(self.K, (len(records), WIDTH), "K")
        values = _array(self.V, keys.shape, "V")
        if any(r.revoked and np.any(values[i] != 0) for i, r in enumerate(records)):
            raise ValueError("revoked value rows must be zero")
        object.__setattr__(self, "K", keys)
        object.__setattr__(self, "V", values)
        object.__setattr__(self, "metadata", records)
        digest = sha256(
            _json(self._header())
            + b"\x00K\x00"
            + keys.tobytes()
            + b"\x00V\x00"
            + values.tobytes()
        ).hexdigest()
        if self.digest != "":
            _digest(self.digest, "digest")
            if self.digest != digest:
                raise ValueError("bank digest mismatch")
        object.__setattr__(self, "digest", digest)

    def _header(self):
        return {
            "format": FORMAT,
            "generation": self.generation,
            "parent_digest": self.parent_digest,
            "rows": len(self.metadata),
            "metadata": [asdict(r) for r in self.metadata],
        }

    @property
    def identity(self):
        return {
            "generation": self.generation,
            "parent_digest": self.parent_digest,
            "digest": self.digest,
        }


def empty():
    """Create generation zero with no assigned weights."""
    return MemoryBank(
        np.empty((0, WIDTH), dtype=F32), np.empty((0, WIDTH), dtype=F32), ()
    )


def _precondition(bank, expected_generation, expected_digest):
    if not isinstance(bank, MemoryBank):
        raise TypeError("bank must be MemoryBank")
    _integer(expected_generation, "expected_generation")
    _digest(expected_digest, "expected_digest")
    if expected_generation != bank.generation or expected_digest != bank.digest:
        raise PreconditionFailed("expected generation/digest does not match bank")


def _receipt(old, new, operation, row):
    return {
        "operation": operation,
        "memory_id": new.metadata[row].memory_id,
        "row": row,
        "revision": new.metadata[row].revision,
        "before": old.identity,
        "after": new.identity,
        "changed_rows": [row],
    }


def put(
    bank,
    *,
    memory_id,
    scope_id,
    key32,
    value32,
    source_id,
    source_revision,
    source_digest,
    expected_generation,
    expected_digest,
    expires_at=None,
):
    """Assign one row, or replace its revision without modifying other rows.

    A memory_id retains its scope. Replacing a tombstone explicitly revives it.
    Duplicate keys under different IDs are retained for query conflict detection.
    """
    _precondition(bank, expected_generation, expected_digest)
    key = _array(key32, (WIDTH,), "key32")
    value = _array(value32, (WIDTH,), "value32")
    rows = [i for i, r in enumerate(bank.metadata) if r.memory_id == memory_id]
    row = rows[0] if rows else len(bank.metadata)
    if not rows and row >= MAX_ENTRIES:
        raise ValueError(f"bank exceeds {MAX_ENTRIES} entries")
    revision = bank.metadata[row].revision + 1 if rows else 1
    if rows and bank.metadata[row].scope_id != scope_id:
        raise ValueError("an existing memory_id cannot change scope_id")
    record = MemoryRecord(
        memory_id,
        scope_id,
        source_id,
        source_revision,
        source_digest,
        expires_at,
        False,
        revision,
    )
    records = list(bank.metadata)
    if rows:
        keys, values = bank.K.copy(), bank.V.copy()
        keys[row], values[row], records[row] = key, value, record
    else:
        keys = np.concatenate((bank.K, key[None]), axis=0)
        values = np.concatenate((bank.V, value[None]), axis=0)
        records.append(record)
    new = MemoryBank(keys, values, tuple(records), bank.generation + 1, bank.digest)
    return new, _receipt(bank, new, "put", row)


def revoke(bank, *, memory_id, expected_generation, expected_digest):
    """Zero the value row and retain the key as an auditable tombstone."""
    _precondition(bank, expected_generation, expected_digest)
    _identifier(memory_id, "memory_id")
    rows = [i for i, r in enumerate(bank.metadata) if r.memory_id == memory_id]
    if not rows:
        raise KeyError(memory_id)
    row = rows[0]
    record = bank.metadata[row]
    if record.revoked:
        raise ValueError("memory_id is already revoked")
    records = list(bank.metadata)
    fields = asdict(record)
    fields.update(revoked=True, revision=record.revision + 1)
    records[row] = MemoryRecord(**fields)
    values = bank.V.copy()
    values[row] = np.float32(0)
    new = MemoryBank(bank.K, values, tuple(records), bank.generation + 1, bank.digest)
    return new, _receipt(bank, new, "revoke", row)


def query(bank, scope_id, key32, now, source_frontiers):
    """Read a source-current exact association; no approximate/semantic matches.

    Multiple unrevoked, unexpired matches are Conflict, even if one source
    frontier is stale. Otherwise lifecycle order is Stale, Expired, Revoked.
    Expiry is inclusive: now >= expires_at. Unknown frontiers are Stale.
    """
    if not isinstance(bank, MemoryBank):
        raise TypeError("bank must be MemoryBank")
    _identifier(scope_id, "scope_id")
    key = _array(key32, (WIDTH,), "key32")
    _time(now, "now")
    if not isinstance(source_frontiers, Mapping):
        raise ValueError("source_frontiers must be a mapping")
    scoped = [i for i, r in enumerate(bank.metadata) if r.scope_id == scope_id]
    result = {
        "status": "Miss",
        "value32": None,
        "selected": None,
        "matches": [],
        "bank": bank.identity,
        "checked_rows": len(scoped),
    }
    if not scoped:
        return result
    keys = bank.K[scoped]
    k64, q64 = keys.astype(np.float64), key.astype(np.float64)
    association = k64 @ q64
    distances = np.einsum("ij,ij->i", k64, k64) + q64 @ q64 - 2 * association
    exact = np.all(keys == key[None], axis=1)
    matches = np.flatnonzero(exact & (np.abs(distances) <= 256 * np.finfo(float).eps))
    if not len(matches):
        return result
    entries = [(int(j), bank.metadata[scoped[j]]) for j in matches]
    result["matches"] = [asdict(r) for _, r in entries]
    active = [
        (j, r)
        for j, r in entries
        if not r.revoked and (r.expires_at is None or now < r.expires_at)
    ]
    if len(active) > 1:
        result["status"] = "Conflict"
        return result
    if not active:
        expired = [(j, r) for j, r in entries if not r.revoked]
        candidates = expired or entries
        result["status"] = "Expired" if expired else "Revoked"
        if len(candidates) == 1:
            result["selected"] = asdict(candidates[0][1])
        return result
    selected, record = active[0]
    result["selected"] = asdict(record)
    frontier = source_frontiers.get(record.source_id)
    if (
        not isinstance(frontier, Mapping)
        or type(frontier.get("source_revision")) is not type(record.source_revision)
        or frontier.get("source_revision") != record.source_revision
        or frontier.get("source_digest") != record.source_digest
    ):
        result["status"] = "Stale"
        return result
    selection = np.zeros(len(scoped), dtype=F32)
    selection[selected] = np.float32(1)
    # Payload is read from the actual V matrix, never from provenance metadata.
    result["value32"] = _array(selection @ bank.V[scoped], (WIDTH,), "value32")
    result["status"] = "Hit"
    return result


def save(bank, directory):
    """Write a new directory containing bank.json and weights.npz, never overwrite."""
    if not isinstance(bank, MemoryBank):
        raise TypeError("bank must be MemoryBank")
    target = Path(directory)
    target.mkdir(parents=True, exist_ok=False)
    with (target / "weights.npz").open("xb") as stream:
        np.savez(stream, K=bank.K, V=bank.V)
    manifest = bank._header()
    manifest["digest"] = bank.digest
    with (target / "bank.json").open("xb") as stream:
        stream.write(_json(manifest))
    return {
        "directory": str(target.resolve()),
        "bank": bank.identity,
        "rows": len(bank.metadata),
    }


def load(directory):
    """Load only non-pickled arrays, validating schema, weights and full digest."""
    target = Path(directory)
    manifest = json.loads(
        (target / "bank.json").read_text(encoding="utf-8"),
        object_pairs_hook=_unique_object,
    )
    expected = {"format", "generation", "parent_digest", "rows", "metadata", "digest"}
    if not isinstance(manifest, dict) or set(manifest) != expected:
        raise ValueError("unexpected bank manifest fields")
    if manifest["format"] != FORMAT:
        raise ValueError("unsupported memory format")
    _digest(manifest["digest"], "digest")
    _integer(manifest["rows"], "rows")
    if manifest["rows"] > MAX_ENTRIES:
        raise ValueError(f"bank exceeds {MAX_ENTRIES} entries")
    if not isinstance(manifest["metadata"], list):
        raise ValueError("metadata must be a list")
    if len(manifest["metadata"]) != manifest["rows"]:
        raise ValueError("row count does not match metadata")
    records = tuple(MemoryRecord(**record) for record in manifest["metadata"])
    with np.load(target / "weights.npz", allow_pickle=False) as archive:
        if len(archive.files) != 2 or set(archive.files) != {"K", "V"}:
            raise ValueError("weights archive must contain only K and V")
        return MemoryBank(
            archive["K"],
            archive["V"],
            records,
            manifest["generation"],
            manifest["parent_digest"],
            manifest["digest"],
        )
