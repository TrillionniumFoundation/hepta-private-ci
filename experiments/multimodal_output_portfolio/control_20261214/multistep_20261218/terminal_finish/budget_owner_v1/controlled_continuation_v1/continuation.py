"""Continue the original master grid under one live process-scoped budget owner."""
from dataclasses import asdict

from adapter import array_sha, cursor_binding_sha, cursor_state_sha
from owner import restore_checkpoint


class OwnedContinuation:
    """Only nonterminal master-grid moves; FINISH owns the final delivery action."""
    def __init__(self, cursor, checkpoint, meter, completed, gate):
        if cursor.model is not gate.model or cursor_binding_sha(cursor) != checkpoint.binding_sha256:
            raise ValueError("Cursor model or runtime binding differs from its shared path")
        self.owner = restore_checkpoint(checkpoint, cursor_state_sha(cursor))
        self.cursor, self.checkpoint = cursor, checkpoint
        self.meter, self.completed, self.gate = meter, completed, gate
        self.receipt = None

    def advance_to(self, target, state_validator):
        cursor = self.cursor
        cursor._validate()
        if type(target) is not int or not cursor.k < target < 25:
            raise ValueError("A strict nonterminal master-grid advance is required")
        if not callable(state_validator):
            raise ValueError("An explicit frozen state validator is required")
        required = 2 * (target - cursor.k)
        before = (self.meter.calls, self.completed(), self.meter.macs)
        previous = self.owner.receipt()
        self.receipt = {
            "kind": "continue", "step_before": cursor.k, "target_step": target,
            "clock_before": float(cursor.grid[cursor.k]), "clock_after": None,
            "checkpoint_before": asdict(self.checkpoint), "checkpoint_after": None,
            "allowance": required, "terminal_reserve": previous["terminal_reserve"],
            "owner_before": previous, "complete": False,
        }
        try:
            # begin rejects stale revisions and reserves FINISH before decoder entry.
            with self.owner.begin(self.checkpoint, cursor_state_sha(cursor),
                                  kind="continue", allowance=required) as attempt:
                with self.gate.route(self.owner, attempt, required):
                    cursor.advance_to(target)
                    state_validator(cursor)
                    after = self.owner.receipt()
                    observed = (self.meter.calls - before[0], self.completed() - before[1],
                                after["entered"] - previous["entered"],
                                after["completed"] - previous["completed"])
                    if observed != (required,) * 4 or cursor.k != target:
                        raise ArithmeticError("The original grid, meter and owner differ")
                    attempt.commit(cursor_state_sha(cursor))
            self.checkpoint = self.owner.checkpoint()
            self.receipt.update(complete=True, checkpoint_after=asdict(self.checkpoint),
                                clock_after=float(cursor.grid[cursor.k]))
            return self.checkpoint
        finally:
            # Even a failed/invalidated cursor's physical last tensor is evidence.
            self.receipt.update(
                entered=self.meter.calls - before[0],
                completed=self.completed() - before[1],
                linear_mac=self.meter.macs - before[2],
                state_array_sha256=array_sha(cursor.state), physical_step=cursor.k,
                cursor_failed=cursor.failed, owner_after=self.owner.receipt(),
            )
