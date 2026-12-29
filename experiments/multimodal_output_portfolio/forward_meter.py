"""Opt-in observation of one serial controller. No admission, completion or model evaluation here."""

from copy import deepcopy
from dataclasses import asdict, dataclass
from threading import Lock

from .baseline_preserving_memory_20261229.controller import OptionalMemoryController
from .forward_process_interface_20261229.budget_types import (
    Binding, Cost, Ticket, canonical, digest, digest_json,
)


@dataclass(frozen=True)
class Source:
    """Caller-declared origin of one callable. No inference from input or output contents."""

    kind: str = "unknown"
    artifact_sha256: str | None = None

    def __post_init__(self):
        if self.kind not in ("unknown", "model_adapter", "factory", "test_stub"):
            raise ValueError("invalid source category")
        if self.artifact_sha256 is not None:
            digest(self.artifact_sha256)


def _match(owner, ticket, binding):
    """Read the actual owner once. Never substitute a caller-supplied cost for its ticket."""
    if not isinstance(ticket, Ticket) or not isinstance(binding, Binding):
        raise ValueError("native ticket and binding required")
    f = ticket.frontier
    snap = owner.inspect(f.run_id)
    proc = [p for p in snap["processes"] if p["process_id"] == f.process_id]
    ops = [o for o in snap["operations"] if o["operation_id"] == ticket.operation_id]
    if len(proc) != 1 or len(ops) != 1:
        raise ValueError("pending operation unavailable")
    p, op = proc[0], ops[0]
    if (snap["run"]["run_id"] != f.run_id or op["run_id"] != f.run_id
            or op["process_id"] != f.process_id
            or canonical(op["ticket"]) != canonical(asdict(ticket))
            or canonical(p["binding"]) != canonical(asdict(binding))):
        raise ValueError("operation identity mismatch")
    return p, op


def _reference(ticket, binding):
    f = ticket.frontier
    return {
        "operation_key": digest_json([f.run_id, f.process_id, ticket.operation_id]),
        "binding_sha256": digest_json(asdict(binding)),
        "resource_profile_digest": binding.resource_profile_digest,
        "ticket_sha256": digest_json(asdict(ticket)),
        "epoch": f.epoch,
        "revision": f.revision,
        "reserved_cost": asdict(ticket.cost),
    }


def _pending(owner, ticket, binding, action):
    p, op = _match(owner, ticket, binding)
    if (ticket.action != action or op["outcome"] != "pending" or p["status"] != "pending"
            or p["pending_operation"] != ticket.operation_id
            or any(p[key] != value for key, value in asdict(ticket.frontier).items())):
        raise ValueError("matching pending owner snapshot required")
    return _reference(ticket, binding)


def check_owner(receipt, owner, ticket, binding):
    """Independent read-back. This cannot grant permission or prove physical execution."""
    _, op = _match(owner, ticket, binding)
    reference = _reference(ticket, binding)
    if canonical(receipt["owner_at_entry"]) != canonical(reference):
        raise ValueError("receipt does not reference this owner operation")
    return {
        "operation_key": reference["operation_key"],
        "owner_outcome": op["outcome"],
        "result_digest": op["result_digest"],
        "receipt_sha256": digest_json(receipt),
    }


class ForwardMeter:
    """Compose a fresh controller around the original callables.

    Pass both owner and binding to require an already admitted, matching ticket for
    every step. The caller controls admission, state persistence and completion.
    A step may encompass multiple calls. Its reservation is recorded only once.
    """

    def __init__(self, fast, memory_factory, *, owner=None, binding=None,
                 baseline=Source(), constructor=Source(), optional=Source(), residual_scale=.05):
        if (owner is None) != (binding is None) or (
                binding is not None and not isinstance(binding, Binding)):
            raise ValueError("owner and binding must be supplied together")
        self._sources = {"baseline": baseline, "optional_init": constructor, "optional_forward": optional}
        if not all(isinstance(x, Source) for x in self._sources.values()):
            raise ValueError("expected declared sources")
        self._owner, self._binding = owner, binding
        self._fast, self._factory = fast, memory_factory
        self._controller = OptionalMemoryController(self._baseline, self._init, residual_scale)
        self._trace = []
        self._used = set()
        self._lock = Lock()
        self._trace_lock = Lock()
        self._current = None

    def receipts(self):
        """Return a detached copy. No input, tensor, cache or exception text is recorded."""
        with self._trace_lock:
            return deepcopy(self._trace)

    def _call(self, phase, fn, *args):
        row, state = self._current
        calls = row["calls"]
        before = calls[-1]["balance_at_entry"] if calls else row["balance_before"]
        # The original controller has debited this phase before invoking this wrapper.
        hit = {
            "index": len(calls),
            "phase": phase,
            "source": asdict(self._sources[phase]),
            "input_count": int(args[0].shape[1]) if args else None,
            "balance_at_entry": state.remaining,
            "logical_debit_since_previous_entry": before - state.remaining,
            "returned": False,
        }
        calls.append(hit)
        value = fn(*args)
        hit["returned"] = True
        return value

    def _baseline(self, tokens, state):
        return self._call("baseline", self._fast, tokens, state)

    def _init(self):
        fn = self._call("optional_init", self._factory)
        if not callable(fn):
            # Preserve upstream behavior for invalid constructor results.
            return fn

        def optional(tokens, state):
            return self._call("optional_forward", fn, tokens, state)
        return optional

    def step(self, tokens, action, state, *, ticket=None):
        if not self._lock.acquire(blocking=False):
            raise RuntimeError("one serial dispatch per meter")
        try:
            return self._step(tokens, action, state, ticket)
        finally:
            self._lock.release()

    def _step(self, tokens, action, state, ticket):
        link = None
        if self._owner is not None:
            link = _pending(self._owner, ticket, self._binding, action)
            if link["operation_key"] in self._used:
                raise ValueError("operation already observed on this meter")
            self._used.add(link["operation_key"])
        elif ticket is not None:
            raise ValueError("ticket requires configured owner and binding")
        previous = state.last_event
        row = {
            "schema": "hepta.forward-observation.v1",
            "index": len(self._trace),
            "action": action if type(action) is str and action in ("BASE", "MEMORY") else None,
            "owner_at_entry": link,
            "observed_cost": dict.fromkeys(asdict(Cost())),
            "balance_before": state.remaining,
            "calls": [],
            "step_returned": False,
        }
        self._current = row, state
        try:
            result = self._controller.step(tokens, action, state)
            row["step_returned"] = True
            return result
        finally:
            self._current = None
            new_event = state.last_event if state.last_event is not previous else None
            row["logical_event"] = None if new_event is None else {
                k: new_event[k] for k in (
                    "inputs", "charged", "remaining", "base_reserve", "position_after", "outcome",
                    "memory_forward_attempted", "memory_initialized")
            }
            row["balance_after"] = state.remaining
            row["terminal"] = state.terminated
            with self._trace_lock:
                self._trace.append(row)
