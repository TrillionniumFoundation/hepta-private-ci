"""Private immutable verified records; trusted serial Python, not a sandbox."""
from dataclasses import dataclass, fields
from legacy_bindings import affine_exact as exact

Rejected = exact.Rejected
BudgetRejected = exact.BudgetRejected


@dataclass(frozen=True, slots=True)
class ArenaLimits:
    max_states: int = 16
    max_additions: int = 16
    max_removals: int = 32
    max_payload_cache_bytes: int = 16777216
    max_state_charge_bytes: int = 67108864
    max_input_bytes: int = 8388608
    max_wrapper_units: int = 100000

    def __post_init__(self):
        hard = dict(max_states=16, max_additions=16, max_removals=32,
                    max_payload_cache_bytes=16777216,
                    max_state_charge_bytes=67108864,
                    max_input_bytes=8388608, max_wrapper_units=100000)
        for field in fields(self):
            value = getattr(self, field.name)
            if type(value) is not int or not 1 <= value <= hard[field.name]:
                raise Rejected("invalid Arena limit: " + field.name)


class _Opaque:
    __slots__ = ("_owner", "_slot")

    def __new__(cls, *args, **kwargs):
        raise TypeError("handles are issued only by an Arena")

    def __setattr__(self, name, value):
        raise TypeError("opaque handles are immutable")

    def __reduce_ex__(self, protocol):
        raise TypeError("handles cannot be copied or serialized")

    def __repr__(self):
        return "<" + type(self).__name__ + ">"


class StateHandle(_Opaque):
    __slots__ = ()


class AdditionHandle(_Opaque):
    __slots__ = ()


class RemovalHandle(_Opaque):
    __slots__ = ()


def _mint(kind, owner, slot):
    obj = object.__new__(kind)
    object.__setattr__(obj, "_owner", owner)
    object.__setattr__(obj, "_slot", slot)
    return obj


@dataclass(frozen=True, slots=True)
class _AdditionRecord:
    handle: object
    value: object
    identity: bytes


@dataclass(frozen=True, slots=True)
class _RemovalRecord:
    handle: object
    tag: str


@dataclass(frozen=True, slots=True)
class _StateRecord:
    handle: object
    value: object
    index: tuple
    encoded_bytes: int


@dataclass(frozen=True, slots=True)
class _Registry:
    additions: tuple = ()
    removals: tuple = ()
    states: tuple = ()
    payload_bytes: int = 0
    state_charge_bytes: int = 0
    empty_slot: object = None


@dataclass(frozen=True, slots=True)
class _Outcome:
    value: object
    root: object = None


class _Meter:
    """High-level operations and observed byte sizes, not machine instructions."""
    def __init__(self, trace, limit):
        self.trace, self.limit = trace, limit
        self.counts = trace["wrapper_work"] = {
            "units_attempted": 0, "units_completed": 0,
            "input_bytes_observed": 0, "payload_identity_bytes_encoded": 0,
            "payload_equality_operand_bytes": 0, "output_bytes_encoded": 0,
            "state_byte_charge_proposed": 0,
        }
        trace["legacy_calls"] = []

    def begin(self, name, count=1):
        self.counts["units_attempted"] += count
        key = name + "_attempted"
        self.counts[key] = self.counts.get(key, 0) + count
        if self.counts["units_attempted"] > self.limit:
            raise BudgetRejected("wrapper work-unit cap exceeded")

    def end(self, name, count=1):
        self.counts["units_completed"] += count
        key = name + "_completed"
        self.counts[key] = self.counts.get(key, 0) + count

    def observe(self, name, count):
        self.counts[name] = self.counts.get(name, 0) + count


def _lookup(index, tag, meter):
    """Sorted immutable (tag, slot) index; returns slot or None."""
    lo, hi = 0, len(index)
    while lo < hi:
        mid = (lo + hi) // 2
        name, slot = index[mid]
        meter.begin("tag_comparison")
        same = name == tag
        meter.end("tag_comparison")
        if same:
            return slot
        meter.begin("tag_comparison")
        less = name < tag
        meter.end("tag_comparison")
        if less:
            lo = mid + 1
        else:
            hi = mid
    return None
