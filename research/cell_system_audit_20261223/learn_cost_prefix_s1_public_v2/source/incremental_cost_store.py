"""Cost-only retention witnesses. No model, directory walk, or runtime authority."""
from dataclasses import dataclass, field
import hashlib
import json
import pathlib

_CAP = 8 * 1048576
_SEAL = object()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("utf-8")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "duplicate cost JSON key")
        out[key] = value
    return out


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite cost JSON")))


def path_name(value):
    require(type(value) is str, "cost path text")
    path = pathlib.PurePosixPath(value)
    require(path.is_absolute() and ".." not in path.parts and str(path) == value,
            "exact absolute cost path")
    return value


@dataclass(frozen=True)
class RetainedCost:
    path: str
    raw_bytes: int
    raw_sha256: str
    record_bytes: bytes
    kind: str
    _seal: object = field(repr=False, compare=False)
    row_index: int | None = None
    _aggregate: object = field(default=None, repr=False, compare=False)

    def verify(self):
        require(self._seal is _SEAL and self.kind in
                ("NEW_COST_AFTER_FILE_FSYNC", "READ_ONLY_EXISTING_COST", "READ_ONLY_AGGREGATE_ROW"),
                "actual retained cost witness")
        require(type(self.record_bytes) is bytes and type(self.raw_bytes) is int
                and 0 <= self.raw_bytes <= _CAP, "bounded retained cost witness")
        if self.kind == "READ_ONLY_AGGREGATE_ROW":
            require(type(self._aggregate) is AggregateRows, "owned aggregate row witness")
            self._aggregate.verify_witness(self)
        else:
            require(self.row_index is None and self._aggregate is None,
                    "per-file witness has no aggregate-row authority")
        return self

    def pin(self):
        self.verify()
        return {"path": self.path, "bytes": self.raw_bytes, "sha256": self.raw_sha256}


def _read_projection(io, selected, *, kind):
    raw = io.pinned(selected, _CAP)
    projection = io.decode(raw)
    require(type(projection) is dict and type(projection.get("cost_record")) is dict,
            "original cost projection object")
    return RetainedCost(path_name(selected["path"]), len(raw), sha(raw),
                        canonical(projection["cost_record"]), kind, _SEAL)


def persist_projection(io, path, projection):
    """Original create-only put_json fsyncs the file; it does not sync ancestors."""
    selected = io.put_json(path, projection, _CAP)
    witness = _read_projection(io, selected, kind="NEW_COST_AFTER_FILE_FSYNC")
    require(witness.record_bytes == canonical(projection["cost_record"]),
            "retained cost exact readback")
    return witness


def observe_existing_projection(io, path, expected_record, budget):
    """Artifact replay only. Never fsync, rewrite or chmod an original."""
    require(type(budget) is dict and set(budget) == {"remaining_bytes", "remaining_files"},
            "bounded cost-only read budget")
    require(budget["remaining_files"] > 0 and budget["remaining_bytes"] > 0,
            "original COST read budget")
    raw = io.read(path, min(_CAP, budget["remaining_bytes"]))
    budget["remaining_files"] -= 1
    budget["remaining_bytes"] -= len(raw)
    projection = io.decode(raw)
    require(type(projection) is dict and type(projection.get("cost_record")) is dict,
            "original cost projection object")
    owned = canonical(projection["cost_record"])
    require(owned == canonical(expected_record),
            "original projection equals immutable ordered COST_RECORDS row")
    return RetainedCost(path_name(str(path)), len(raw), sha(raw), owned,
                        "READ_ONLY_EXISTING_COST", _SEAL)


@dataclass(frozen=True)
class AggregateRows:
    """One verified original array, not reconstructed per-phase projection files."""
    _raw: bytes = field(repr=False)
    _pin_bytes: bytes = field(repr=False)
    _rows: tuple = field(repr=False)
    _seal: object = field(repr=False, compare=False)

    def pin(self):
        require(self._seal is _SEAL, "actual read-only aggregate owner")
        return decode(self._pin_bytes)

    def raw(self):
        require(self._seal is _SEAL, "actual read-only aggregate owner")
        return self._raw

    def snapshot(self):
        require(self._seal is _SEAL, "actual read-only aggregate owner")
        return [decode(raw) for raw in self._rows]

    def witness(self, index):
        require(self._seal is _SEAL and type(index) is int and 0 <= index < len(self._rows),
                "exact original aggregate row index")
        selected = self.pin()
        return RetainedCost(selected["path"], selected["bytes"], selected["sha256"],
                            self._rows[index], "READ_ONLY_AGGREGATE_ROW", _SEAL, index, self)

    def verify_witness(self, witness):
        require(self._seal is _SEAL and witness._aggregate is self
                and type(witness.row_index) is int and 0 <= witness.row_index < len(self._rows),
                "same immutable aggregate owner and bounded original index")
        selected = self.pin()
        require((witness.path, witness.raw_bytes, witness.raw_sha256)
                == (selected["path"], selected["bytes"], selected["sha256"])
                and witness.record_bytes == self._rows[witness.row_index],
                "same actual aggregate FilePin and owned canonical row")


def observe_aggregate_original(io, selected, expected_records):
    """Exactly one read of the pinned aggregate; no per-phase path is opened."""
    require(type(expected_records) is int and 0 <= expected_records <= 20000,
            "bounded fixed aggregate record count")
    selected_bytes = canonical(selected)
    selected = decode(selected_bytes)
    path_name(selected["path"])
    raw = io.pinned(selected, _CAP)
    rows = decode(raw)
    require(type(rows) is list and len(rows) == expected_records
            and all(type(row) is dict for row in rows), "original whole COST array")
    return AggregateRows(raw, selected_bytes, tuple(canonical(row) for row in rows), _SEAL)
