"""Bounded receipts for the separately owned fixed-checkpoint inference plant.
SOURCE_ONLY. No model/provider is invoked by preparing this file.
"""
from dataclasses import dataclass
from fractions import Fraction
import math
import traceback

PRICE = Fraction(1, 1048576)
WORK = (
    "owner_open_calls", "model_construct_calls", "head_construct_calls", "restore_calls",
    "restore_copy_bytes", "parameter_word_copy_bytes",
    "parameter_word_hash_bytes", "parameter_comparison_bytes",
    "metadata_guard_calls", "metadata_tensor_items", "metadata_module_items",
    "metadata_configuration_bytes", "source_read_bytes", "source_hash_bytes",
    "input_hash_bytes", "parent_validation_calls", "evidence_tensor_copy_bytes",
    "evidence_tensor_hash_bytes", "evidence_contiguous_bytes",
    "public_view_calls", "owner_close_calls", "qualification_fault_calls",
)
MAX_EVENTS = 4096
MAX_PUBLIC_CALLS = 64


def need(ok, message):
    if not ok:
        raise ValueError(message)


def issue(error):
    try:
        message = str(error)[:4096]
    except BaseException:
        message = "<error message unavailable>"
    try:
        trace = "".join(traceback.format_exception(type(error), error,
                            error.__traceback__))[-16384:]
    except BaseException:
        trace = "<trace unavailable>"
    return dict(type=type(error).__name__, message=message, traceback=trace)


def freeze(value, depth=0):
    """Only immutable data leaves the public API. No arbitrary object's repr."""
    need(depth <= 80, "bounded immutable public tree")
    if value is None or type(value) in (bool, int, str, bytes):
        return value
    if type(value) is float:
        need(math.isfinite(value), "finite public scalar")
        return value
    if type(value) is Fraction:
        return ("fraction", value.numerator, value.denominator)
    if type(value) is dict:
        need(all(type(k) is str for k in value), "string receipt keys")
        return ("mapping", tuple((k, freeze(v, depth+1)) for k, v in value.items()))
    if type(value) in (tuple, list):
        return ("sequence", tuple(freeze(v, depth+1) for v in value))
    raise TypeError("public API accepts no Tensor, module, callback or arbitrary object")


def thaw(value):
    """Qualification convenience: construct new containers, never owned aliases."""
    if type(value) is tuple and value:
        if value[0] == "mapping":
            return {k: thaw(v) for k, v in value[1]}
        if value[0] == "sequence":
            return tuple(thaw(v) for v in value[1])
        if value[0] == "fraction":
            return Fraction(value[1], value[2])
    return value


@dataclass(frozen=True)
class Reply:
    status: str
    value: object
    error: object = None


class Meter:
    """Positive declared tariffs; separate completed lower bounds on failure."""
    def __init__(self):
        self.started = {k: 0 for k in WORK}
        self.completed = dict(self.started)
        self.events = []
        self.extra_failed_work_unknown = False

    def _units(self, units):
        need(type(units) is dict and all(k in self.started and type(v) is int and
             0 <= v <= 1 << 40 for k, v in units.items()), "explicit bounded work")

    def perform(self, phase, label, units, body):
        self._units(units)
        need(len(self.events) < MAX_EVENTS, "owner work event budget")
        row = dict(index=len(self.events), phase=phase, label=label,
                   units=dict(units), status="STARTED")
        self.events.append(row)
        for k, v in units.items():
            self.started[k] += v
        try:
            result = body()
        except BaseException as error:
            row.update(status="FAILED", error=issue(error))
            self.extra_failed_work_unknown = True
            raise
        for k, v in units.items():
            self.completed[k] += v
        row["status"] = "COMPLETED"
        return result

    def observed(self, phase, label, started, completed):
        """A fixed original journal is evidence of an already completed prefix."""
        self._units(started); self._units(completed)
        need(all(completed.get(k, 0) <= v for k, v in started.items()) and
             set(completed) <= set(started), "observed prefix cannot exceed start")
        need(len(self.events) < MAX_EVENTS, "owner work event budget")
        for k, v in started.items():
            self.started[k] += v
        for k, v in completed.items():
            self.completed[k] += v
        partial = started != completed
        self.extra_failed_work_unknown |= partial
        self.events.append(dict(index=len(self.events), phase=phase, label=label,
            started_units=dict(started), completed_units=dict(completed),
            status="OBSERVED_PARTIAL" if partial else "OBSERVED_COMPLETED",
            source="PINNED_ORIGINAL_RESTORE_JOURNAL"))

    def subtotal(self):
        return PRICE * sum(self.completed.values())

    def report(self):
        return dict(prices={k: PRICE for k in WORK},
            work_started=dict(self.started), work_completed=dict(self.completed),
            known_completed_fee=self.subtotal(),
            additional_failed_work_unquantified=self.extra_failed_work_unknown,
            hardware_price_measured=False, all_host_instructions_measured=False,
            events=list(self.events))


class _AppendFault(list):
    """Qualification-only controlled partial commit, never an actor callback."""
    def append(self, item):
        raise MemoryError("owned E7 fixed generation-history append fault")
