"""One consumable terminal action on an already verified fixed-grid prefix."""
import hashlib

import torch


def array_sha(value):
    return hashlib.sha256(value.detach().contiguous().cpu().numpy().tobytes()).hexdigest()


class TerminalAction:
    """Consume a prefix once, charging actual calls; preserve the prefix bytes.

    The caller owns the cursor and its external enter/complete counters. The
    inherited 2*k work is carried by the verified prefix receipt, not rerun here.
    A failed attempted finish is closed and cannot be retried through this object.
    """

    def __init__(self, cursor, meter, completed, nfe_cap):
        if type(nfe_cap) is not int or not 0 <= nfe_cap <= 50:
            raise ValueError("NFE cap must be an integer from 0 through 50")
        cursor._validate()
        if 2 * cursor.k > nfe_cap:
            raise ValueError("Inherited prefix work already exceeds cap")
        self._cursor, self._meter, self._completed = cursor, meter, completed
        self._step, self._state_sha = cursor.k, array_sha(cursor.state)
        self._cap, self._closed, self.receipt = nfe_cap, False, None

    @torch.no_grad()
    def finish(self):
        if self._closed:
            raise RuntimeError("Terminal action is already consumed or failed")
        c = self._cursor
        c._validate()
        if c.k != self._step or array_sha(c.state) != self._state_sha:
            raise ValueError("Owned prefix changed after action construction")
        required = 0 if c.k == 25 else 2
        if 2 * c.k + required > self._cap:
            raise ValueError("The terminal decoder work is not reserved")
        before = (self._meter.calls, self._completed(), self._meter.macs)
        self._closed = True
        self.receipt = {"prefix_step": c.k, "prefix_u": float(c.grid[c.k]),
                        "terminal_u": 1.0, "inherited_batch_nfe": 2 * c.k,
                        "nfe_cap": self._cap, "reserved_new_batch_nfe": required,
                        "complete": False, "prefix_state_sha256": self._state_sha}
        try:
            if c.k == 25:
                result = c.terminal_output()
            else:
                result = c.sampler.step(c.state.detach().clone(), c.grid_pos,
                                        c.grid[c.k], c.grid[25], c.model, c.y,
                                        c.y_null, z_cond=c.context, method="euler")
                result = result.squeeze(1)
            if (result.dtype != torch.float32 or result.device.type != "cpu"
                    or tuple(result.shape) != (8, 768) or not torch.isfinite(result).all()):
                raise ArithmeticError("Invalid terminal feature geometry or value")
            c._validate()
            if c.k != self._step or array_sha(c.state) != self._state_sha:
                raise ArithmeticError("Terminal action mutated the saved prefix")
            if (self._meter.calls - before[0] != required
                    or self._completed() - before[1] != required):
                raise ArithmeticError("Actual decoder call counts differ from action contract")
            copied = result.detach().clone()
            self.receipt.update(complete=True, terminal_sha256=array_sha(copied),
                                action="identity" if c.k == 25 else "euler_to_endpoint")
            return copied
        finally:
            entered = self._meter.calls - before[0]
            self.receipt.update(entered_batch_nfe=entered,
                                completed_batch_nfe=self._completed() - before[1],
                                new_linear_mac=self._meter.macs - before[2],
                                accounted_path_batch_nfe=2 * self._step + entered,
                                retry_allowed=False)
