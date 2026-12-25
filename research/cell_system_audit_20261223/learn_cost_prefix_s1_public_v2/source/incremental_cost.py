"""Owned incremental COST prefix. The original schema/auditor remain authoritative."""
from dataclasses import dataclass, field
from fractions import Fraction
import hashlib

from incremental_summary import Aggregate, combine
from incremental_cost_store import canonical, decode, path_name, require, RetainedCost

def binding_for(study_root, config_pin, go_pin, source_manifest_pin, snapshot):
    """Stable actual owner/clock inputs, not a new timing sample or permission."""
    require(type(snapshot) is dict and "owner_binding" in snapshot and "clock_id" in snapshot,
            "actual original runtime identity")
    return {"schema": "hepta.learn.cost-prefix-binding.v1",
            "study_root": path_name(str(study_root)),
            "execution_inputs": config_pin, "original_go": go_pin,
            "source_manifest": source_manifest_pin, "clock_id": snapshot["clock_id"],
            "runtime_owner": snapshot["owner_binding"]}


@dataclass(frozen=True)
class AppendTicket:
    old_count: int
    old_identity: str
    record_bytes: bytes
    cost_path: str
    _owner: object = field(repr=False, compare=False)


class VerifiedCostPrefix:
    """Structural cost cache only. It never grants science, deadline or E rights."""
    def __init__(self, schema, reference, binding, *, replay_only=False):
        require(type(binding) is dict and bool(binding), "exact nonempty prefix owner binding")
        require(type(replay_only) is bool, "explicit replay-only mode")
        self._schema, self._reference = schema, reference
        self._binding = canonical(binding)
        require(len(self._binding) <= 65536, "bounded immutable owner binding")
        self._identity = hashlib.sha256(b"hepta.cost-prefix.owner.v1\0" + self._binding).hexdigest()
        self._rows, self._pins = [], []
        self._phases, self._receipts = {}, set()
        self._last_end, self._unresolved = {}, set()
        self._groups = {k: Aggregate(schema) for k in ("unit_science", "shared_science", "engineering")}
        self._units = {u: Aggregate(schema) for u in schema.UNITS}
        self._owner = object()
        self._pending = None
        self._broken = False
        self._replay_only = replay_only

    @classmethod
    def from_originals(cls, records, schema, reference, binding, *, replay_only=False):
        # The caller has already retained/re-read originals and their cold phase
        # closure. We take our own bytes, never retain its dict/list aliases.
        require(type(records) is list and len(records) <= schema.MAX_RECORDS, "record list bound")
        for row in records:
            schema.validate_phase(row)
        owned = [canonical(row) for row in records]
        originals = [decode(raw) for raw in owned]
        expected = reference.audit(originals)
        obj = cls(schema, reference, binding, replay_only=replay_only)
        try:
            for raw in owned:
                obj._check_row(decode(raw))
                obj._install(raw, None)
            require(obj.report() == expected, "cold full audit equals incremental prefix")
        except BaseException:
            obj._broken = True
            raise
        return obj

    def _ready(self):
        require(not self._broken and self._pending is None, "cost prefix blocked or uncommitted")

    def require_binding(self, binding):
        self._ready()
        require(not self._replay_only, "artifact replay cannot admit live work")
        require(canonical(binding) == self._binding, "same immutable cost-prefix owner")

    def diagnostic_state(self):
        return {"records": len(self._rows), "prefix_identity": self._identity,
                "broken": self._broken, "uncommitted_append": self._pending is not None,
                "uncommitted_or_unknown_cost_must_not_be_zero": self._broken or self._pending is not None,
                "replay_only": self._replay_only, "scientific_authority": False}

    def __len__(self):
        return len(self._rows)

    def __iter__(self):
        self._ready()
        return (decode(raw) for raw in tuple(self._rows))

    def __contains__(self, record):
        return self.contains_exact(record)

    def snapshot(self):
        self._ready()
        return [decode(raw) for raw in self._rows]

    def contains_exact(self, record):
        self._ready()
        require(type(record) is dict, "exact cost membership object")
        return self._phases.get(record.get("phase_id")) == canonical(record)

    def _check_row(self, row):
        s = self._schema
        require(len(self._rows) < s.MAX_RECORDS, "record list bound")
        s.validate_phase(row)
        require(row["phase_id"] not in self._phases, "duplicate phase identity")
        require(row["receipt_sha256"] not in self._receipts, "same raw receipt double counted")
        if row["category"] == "unit_science":
            unit = row["unit"]
            require(unit not in self._unresolved, "new phase after unresolved unit work")
            key = (unit, row["clock_id"])
            if key in self._last_end:
                require(row["started_ns"] >= self._last_end[key], "overlapping/reordered phases")
            output, previous = row["retained_unit_output_bytes"], self._units[unit].last_output
            require(output is None or previous is None or output >= previous,
                    "create-only retained output decreased")

    def prepare_append(self, record, *, cost_path):
        self._ready()
        # An exception from validation itself is fail-stop. The caller retains
        # its original PHASE_BEGIN/inflight marker; it cannot resume with zero.
        self._broken = True
        self._schema.validate_phase(record)
        raw = canonical(record)
        self._check_row(decode(raw))
        ticket = AppendTicket(len(self._rows), self._identity, raw, path_name(str(cost_path)), self._owner)
        self._pending = ticket
        self._broken = False
        return ticket

    def commit_after_cost_retained(self, ticket, witness):
        # All errors poison this object. A successful original COST write cannot
        # be forgotten by reusing the old cache after an interrupted commit.
        was_broken = self._broken
        self._broken = True
        require(not was_broken and type(ticket) is AppendTicket and self._pending is ticket
                and ticket._owner is self._owner
                and ticket.old_count == len(self._rows) and ticket.old_identity == self._identity,
                "one exact pending cost-prefix ticket")
        require(type(witness) is RetainedCost, "retained COST witness type")
        witness.verify()
        require(witness.path == ticket.cost_path and witness.record_bytes == ticket.record_bytes,
                "same pending row and actual retained COST")
        if witness.kind == "READ_ONLY_AGGREGATE_ROW":
            binding = decode(self._binding)
            require(self._replay_only and witness.row_index == ticket.old_count
                    and "original_cost_records" in binding
                    and binding["original_cost_records"] == witness.pin(),
                    "replay-only next row from the exact bound aggregate")
        require(self._replay_only or witness.kind == "NEW_COST_AFTER_FILE_FSYNC",
                "live COST requires new file fsync and readback")
        self._check_row(decode(ticket.record_bytes))
        self._install(ticket.record_bytes, witness.pin())
        self._pending = None
        self._broken = False
        return self._identity

    def _install(self, raw, retained_pin):
        # No admission can use a partially updated state: caller sets blocked
        # before entering this mutation and clears it only after completion.
        row = decode(raw)
        self._groups[row["category"]].add(row)
        if row["category"] == "unit_science":
            unit = row["unit"]
            self._units[unit].add(row)
            if row["finished_ns"] is None:
                self._unresolved.add(unit)
            else:
                self._last_end[(unit, row["clock_id"])] = row["finished_ns"]
        self._phases[row["phase_id"]] = raw
        self._receipts.add(row["receipt_sha256"])
        self._rows.append(raw)
        self._pins.append(None if retained_pin is None else canonical(retained_pin))
        self._identity = hashlib.sha256(
            b"hepta.cost-prefix.append.v1\0" + bytes.fromhex(self._identity)
            + len(raw).to_bytes(8, "big") + raw).hexdigest()

    def unit_report(self, unit):
        self._ready()
        require(unit in self._units, "fixed arm/seed unit")
        return self._units[unit].unit_report()

    def report(self):
        self._ready()
        s = self._schema
        units = {u: a.unit_report() for u, a in self._units.items()}
        shared = self._groups["shared_science"].summary()
        scientific = combine(self._groups["unit_science"].summary(), shared, s)
        def allocated(value):
            if value is None:
                return None
            fraction = Fraction(value, len(s.UNITS))
            return {"num": fraction.numerator, "den": fraction.denominator}
        return {
            "schema": "hepta.learn.har.cost-audit.v1",
            "fixed_units": len(s.UNITS),
            "units_with_records": sum(a.n != 0 for a in self._units.values()),
            "missing_units": [u for u, a in self._units.items() if not a.n],
            "units": units,
            "shared_scientific_cost": shared,
            "shared_allocation_denominator": len(s.UNITS),
            "shared_allocated_per_unit": {
                key: allocated(shared[key]) for key in
                ("active_ns", "active_ns_known_lower_bound", "cpu_ns_complete_tree", "bytes_written")},
            "scientific_totals_recorded_once": scientific,
            "engineering_cost_separate": self._groups["engineering"].summary(),
            "all_recorded_scientific_costs_complete": bool(self._rows)
                and all(v["recorded_costs_complete"] for v in units.values())
                and scientific["active_ns"] is not None and scientific["cpu_ns_complete_tree"] is not None
                and scientific["bytes_written"] is not None
                and all(scientific["counts"][k]["exact"] is not None for k in s.INTERVAL_COUNTS)
                and self._groups["unit_science"].all_simultaneous
                and self._groups["shared_science"].all_simultaneous,
            "scientific_completion_established": False,
            "authority": "OFFLINE_STRUCTURAL_AUDIT_OF_CALLER_SUPPLIED_ORIGINAL_RECORDS",
            "limits": {"active_ns_per_unit": s.ACTIVE_LIMIT_NS, "rss_bytes": s.RSS_LIMIT_BYTES,
                       "retained_output_bytes": s.OUTPUT_LIMIT_BYTES,
                       "training_reader_reserved_per_generation": s.READER_TRAIN_LIMIT},
            "native_or_reader_calls_executed_by_auditor": 0,
        }

    def final_compare_with_reference(self):
        self._ready()
        original = self._reference.audit(self.snapshot())
        require(self.report() == original, "final full auditor equality for every field")
        return original
