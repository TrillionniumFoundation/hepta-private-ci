"""Same caller Work, bounded arithmetic records, and no filesystem effects."""
import hashlib
import json

from finite_census_interval_v2 import interval_fixed as f
from h36_p256_fixed_family_v1.common import begin, entry, fail
from h36_p256_fixed_family_v1.inherited_work import Work

S = 1 << 256
T = 10_000_000_000
MAX_BYTES = 64 << 20
MAX_FILES = 128
MAX_BODY = 12 << 20
MAX_STEPS = 200_000
COSTS = {"point": 2, "rational": 8, "add": 4, "sub": 6, "mul": 16,
         "div": 16, "intersect": 2, "interval": 2}
OPS = {"point": f.point, "rational": f.rational, "add": f.add,
       "sub": f.sub, "mul": f.mul, "div": f.div,
       "intersect": f.intersect, "interval": f.Interval}
STAGES = frozenset(("entry", "profile", "binding", "bank_record", "bank_match",
    "gram_element", "gram_finish", "topology_axis", "topology_node",
    "topology_finish", "family_return", "weights", "weight_row", "quadratic",
    "mask", "compiled_node", "point_binding", "current", "path_slot",
    "point_return", "record_encode", "record_hash", "record_return",
    "family_check", "cover_check", "cell_row", "radius_row", "coverage_bound",
    "cover_start", "cover_split", "cover_prune", "cover_sample", "cover_return",
    "node_begin", "table_row", "tail_domain", "node_choice", "policy_node",
    "node_commit", "numeric_finish"))


def need(ok, code):
    if not ok:
        raise ValueError(code)


def bounded_int(value, bits, code):
    need(type(value) is int and value.bit_length() <= bits, code)
    return value


def integer(value, low, high, code):
    need(type(value) is int and low <= value <= high, code)
    return value


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    need(type(value) is str and len(value) == 64
         and all(c in "0123456789abcdef" for c in value), "SHA256_FIELD")
    return value


def identifier(value):
    need(type(value) is str and 1 <= len(value) <= 96
         and all(c.isascii() and (c.isalnum() or c in "_.:-") for c in value),
         "FINITE_IDENTIFIER")
    return value


def ceildiv(n, d):
    need(type(n) is int and type(d) is int and d > 0, "INTEGER_DIVISION")
    return -((-n) // d)


class Meter:
    """Reservations and returns are distinct; every last return precedes check."""
    def __init__(self, work, trace, inputs):
        begin(work, trace, inputs)
        self.work, self.p = work, trace
        trace.update(steps_attempted=0, steps_completed=0, operation_attempts={},
            operation_returns={}, last_operation=None, partial_operations=[],
            pending_value=None, pending_original=None, numeric_provisional=None,
            numeric_returned=False)
        try:
            need(isinstance(work, Work), "PINNED_SHARED_M4_WORK_REQUIRED")
            trace["entry_units_before"] = work.units
            self.step("entry", 98304, lambda: entry(work, trace))
        except BaseException as error:
            self.failed(error)
            raise

    def step(self, kind, units, function, arguments=()):
        need(kind in STAGES or kind in OPS, "CLOSED_STAGE")
        integer(units, 1, 32 << 20, "BOUNDED_RESERVATION")
        p = self.p
        need(p["steps_attempted"] < MAX_STEPS, "METER_STEP_CAP")
        p["steps_attempted"] += 1
        p["operation_attempts"][kind] = p["operation_attempts"].get(kind, 0) + 1
        row = dict(kind=kind, units=units, arguments=arguments,
                   value=None, returned=False)
        p["last_operation"] = row
        if kind in OPS:
            need(len(p["partial_operations"]) < 16, "PARTIAL_OPERATION_CAP")
            p["partial_operations"].append(row)
        self.work.check()
        self.work.take("h36_weight." + kind, units)
        value = function()
        row["value"], row["returned"] = value, True
        p["steps_completed"] += 1
        p["operation_returns"][kind] = p["operation_returns"].get(kind, 0) + 1
        self.work.check()
        return value

    def call(self, kind, *arguments):
        need(kind in OPS, "FIXED_P256_PRIMITIVE")
        return self.step(kind, COSTS[kind], lambda: OPS[kind](*arguments), arguments)

    def group(self, name):
        self.p["operation_group"] = name
        self.p["partial_operations"] = []

    def failed(self, error):
        if self.p["primary"] is None:
            fail(self.p, error)
        elif self.p["primary"] is not error:
            self.p["secondary"].append((error, error.__traceback__))


class Journal:
    """Only original bytes; it is an in-memory log, not owner storage admission."""
    def __init__(self, work):
        need(isinstance(work, Work), "ORIGINAL_WORK")
        self.work, self.rows, self.names = work, [], set()
        self.total = 0
        self.point_attempts = 0
        self.cover_events = 0
        self.cover_head = None
        self.pending = None

    def put(self, name, raw, cap, m):
        need(m.work is self.work, "SAME_WORK")
        identifier(name)
        need(type(raw) is bytes and 0 < len(raw) <= cap <= MAX_BODY,
             "ORIGINAL_BODY_CAP")
        row = dict(name=name, bytes=len(raw), sha256=None, raw=raw)
        self.pending = m.p["pending_original"] = row
        need(name not in self.names and len(self.rows) < MAX_FILES
             and self.total + len(raw) <= MAX_BYTES, "FINITE_ORIGINAL_LOG")
        def retain():
            row["sha256"] = sha(raw)
            self.rows.append(row)
            self.names.add(name)
            self.total += len(raw)
            return row["sha256"]
        key = m.step("record_hash", max(1, len(raw)), retain)
        self.pending = None
        m.p["pending_original"] = None
        return key

    def record(self, name, value, cap, m):
        return self.build_record(name, lambda: value, cap, m)

    def build_record(self, name, build, cap, m):
        integer(cap, 1, MAX_BODY, "SERIALIZED_CAP")
        def encode():
            value = build()
            m.p["pending_value"] = value
            raw = canonical(value)
            m.p["pending_original"] = dict(name=name, raw=raw,
                                            bytes=len(raw), sha256=None)
            need(0 < len(raw) <= cap, "CANONICAL_CAP")
            return raw
        raw = m.step("record_encode", cap, encode)
        key = self.put(name, raw, cap, m)
        m.p["pending_value"] = None
        return raw, key

    def snapshot(self):
        return tuple((r["name"], r["bytes"], r["sha256"]) for r in self.rows)
