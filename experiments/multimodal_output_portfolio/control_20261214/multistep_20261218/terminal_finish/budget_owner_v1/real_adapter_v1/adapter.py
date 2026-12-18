"""Draft real-decoder bridge: shared owner, independent entry/completion meter, old FINISH."""
from contextlib import contextmanager
from dataclasses import asdict
import hashlib
import json
import threading

from owner import restore_checkpoint
from terminal_action import TerminalAction, array_sha


def cursor_binding_sha(cursor):
    cursor._validate()
    return hashlib.sha256(json.dumps(cursor.binding, sort_keys=True, allow_nan=False).encode()).hexdigest()


def cursor_state_sha(cursor):
    cursor._validate()
    identity = {"state_array_sha256": array_sha(cursor.state), "step": cursor.k, "clock": float(cursor.grid[cursor.k]), "cursor_total_budget": cursor.total_budget, "binding_sha256": cursor_binding_sha(cursor)}
    return hashlib.sha256(json.dumps(identity, sort_keys=True, allow_nan=False).encode()).hexdigest()


class DecoderGate:
    """One serial instrumented decoder; the original bound forward and outputs are retained."""
    def __init__(self, model, meter, completed):
        if "_hepta_owner_gate" in model.__dict__:
            raise RuntimeError("A decoder already has an owner gate")
        self.model, self.meter, self.completed = model, meter, completed
        self.original = model.forward
        self.had_forward = "forward" in model.__dict__
        self.original_attribute = model.__dict__.get("forward")
        self.active, self.routes = None, []
        self.guard = model.register_forward_pre_hook(self._pre, prepend=True)
        model.__dict__["_hepta_owner_gate"] = self
        model.forward = self._forward

    def _pre(self, module, args):
        r = self.active
        if r is None or threading.get_ident() != r["thread"]:
            raise RuntimeError("Every decoder invocation requires the active path owner")
        physical = self.meter.calls - r["base"][0]
        owned = r["owner"].receipt()["entered"] - r["owner_base"][0]
        if physical != owned or physical >= r["allowance"]:
            raise ValueError("Unreserved invocation or entry ledger disagreement")

    def _forward(self, *args, **kwargs):
        r = self.active
        if r is None or threading.get_ident() != r["thread"]:
            raise RuntimeError("Direct decoder forward lacks a serial owner")
        owned = r["owner"].receipt()["entered"] - r["owner_base"][0]
        if self.meter.calls - r["base"][0] != owned + 1:
            raise RuntimeError("The independent decoder entry hook did not admit exactly one call")
        return r["attempt"].call(self.original, *args, **kwargs)

    @contextmanager
    def route(self, owner, attempt, allowance):
        if self.active is not None or self.model.__dict__.get("_hepta_owner_gate") is not self:
            raise RuntimeError("Decoder routing is already active or detached")
        before = owner.receipt()
        r = {"owner": owner, "attempt": attempt, "allowance": allowance, "thread": threading.get_ident(), "base": (self.meter.calls, self.completed(), self.meter.macs), "owner_base": (before["entered"], before["completed"])}
        self.active = r
        try:
            yield
        finally:
            after = owner.receipt()
            row = {"allowance": allowance, "entered": self.meter.calls - r["base"][0], "completed": self.completed() - r["base"][1], "linear_mac": self.meter.macs - r["base"][2], "owner_entered": after["entered"] - r["owner_base"][0], "owner_completed": after["completed"] - r["owner_base"][1], "trace_start": r["base"][0], "trace_end": self.meter.calls}
            row["ledgers_equal"] = (row["entered"], row["completed"]) == (row["owner_entered"], row["owner_completed"])
            self.routes.append(row)
            self.active = None

    def close(self):
        if self.active is not None:
            raise RuntimeError("Cannot remove an active decoder route")
        if self.model.__dict__.get("_hepta_owner_gate") is not self or self.model.forward != self._forward:
            raise RuntimeError("Decoder instrumentation identity changed")
        self.guard.remove()
        if self.had_forward:
            self.model.forward = self.original_attribute
        else:
            delattr(self.model, "forward")
        del self.model.__dict__["_hepta_owner_gate"]
        if self.model.forward != self.original:
            raise RuntimeError("Original decoder forward was not restored")


class OwnedTerminal:
    """Wrappers and separately restored cursors attach to one authoritative live path."""
    def __init__(self, cursor, checkpoint, meter, completed, gate):
        if cursor.model is not gate.model or cursor_binding_sha(cursor) != checkpoint.binding_sha256:
            raise ValueError("Cursor model or complete binding differs from the shared path")
        self.owner = restore_checkpoint(checkpoint, cursor_state_sha(cursor))
        self.cursor, self.checkpoint, self.meter, self.completed, self.gate = cursor, checkpoint, meter, completed, gate
        self.receipt, self.last_output = None, None

    def finish(self, output_validator):
        if not callable(output_validator):
            raise ValueError("An explicit frozen output validator is required")
        c = self.cursor
        c._validate()
        required = 0 if c.k == 25 else 2
        before = (self.meter.calls, self.completed(), self.meter.macs)
        previous = self.owner.receipt()
        self.receipt = {"checkpoint": asdict(self.checkpoint), "required_new_calls": required, "complete": False, "legacy_terminal": None}
        legacy = None
        try:
            with self.owner.begin(self.checkpoint, cursor_state_sha(c), kind="terminal", allowance=required) as attempt:
                with self.gate.route(self.owner, attempt, required):
                    legacy = TerminalAction(c, self.meter, self.completed, previous["cap"])
                    value = legacy.finish()
                    self.last_output = value.detach().clone()
                    output_validator(self.last_output)
                    after = self.owner.receipt()
                    if (self.meter.calls - before[0], self.completed() - before[1], after["entered"] - previous["entered"], after["completed"] - previous["completed"]) != (required,) * 4:
                        raise ArithmeticError("Physical and owner entry/completion ledgers differ")
                    attempt.commit(array_sha(self.last_output))
            self.receipt["complete"] = True
            return self.last_output
        finally:
            self.receipt.update(entered=self.meter.calls - before[0], completed=self.completed() - before[1], linear_mac=self.meter.macs - before[2], owner=self.owner.receipt(), legacy_terminal=None if legacy is None else legacy.receipt)
