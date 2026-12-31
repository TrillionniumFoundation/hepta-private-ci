"""Fixed mechanical subprocesses. Run only after the owner protocol is published."""
import argparse
import os
import signal
import sys

import numpy as np

from ..leased_stem_20261230.model import Stem
from .codec import canonical
from .owner import ClockOwner

SYMBOLS = (1, -1, -1, 1, 1, 1, -1, 1, -1, -1, 1, 1)
SESSION = "fixed-mechanical-sequence"


def inputs(index, variant=0):
    if type(index) is not int or not 0 <= index < len(SYMBOLS) or variant not in (0, 1):
        raise ValueError("fixed mechanical input index/variant required")
    value = np.array([SYMBOLS[index]]+[((index+1)*(j+3) % 17-8)/8 for j in range(1, 32)], dtype="<f8")
    if variant:
        value[0] *= -1
    return value


def emit(record):
    print(canonical(record), flush=True)


def instrument(callback):
    """Count only after the real frozen Stem.step returns; never replace its math."""
    original = Stem.step
    counter = [0]
    def counted(cell, *args, **kwargs):
        result = original(cell, *args, **kwargs)
        counter[0] += 1
        callback(dict(event="actual_core_step_returned", ordinal=counter[0], pid=os.getpid(),
                      core_id=cell.core_id, cursor=result[1].cursor))
        return result
    Stem.step = counted
    return original, counter


class CrashBeforeCommit(ClockOwner):
    def _before_commit(self, kind, sequence):
        if kind == "observe":
            emit(dict(event="fault_before_commit", kind=kind, sequence=sequence, pid=os.getpid()))
            os.kill(os.getpid(), signal.SIGKILL)


def run(arguments):
    original, counter = instrument(emit)
    cls = CrashBeforeCommit if arguments.mode == "observe_crash_before" else ClockOwner
    try:
        with cls(arguments.db, protocol_commit=arguments.protocol_commit) as owner:
            receipts = []
            if arguments.mode == "chunk":
                for index in range(arguments.start, arguments.stop):
                    receipts.append(owner.forecast(SESSION, 2*index))
                    receipts.append(owner.observe(SESSION, 2*index+1, inputs(index)))
                if arguments.query:
                    receipts.append(owner.terminal(SESSION, 2*arguments.stop))
            elif arguments.mode == "forecast_crash_after":
                receipt = owner.forecast(SESSION, arguments.sequence)
                emit(dict(event="forecast_committed_before_crash", receipt=receipt, pid=os.getpid()))
                os.kill(os.getpid(), signal.SIGKILL)
            elif arguments.mode in ("observe_crash_before", "observe_crash_after", "observe"):
                receipt = owner.observe(SESSION, arguments.sequence, inputs(arguments.index, arguments.variant))
                if arguments.mode == "observe_crash_after":
                    emit(dict(event="observe_committed_before_receipt_loss", sequence=arguments.sequence,
                              state_sha256=receipt["state_sha256"], pid=os.getpid()))
                    os.kill(os.getpid(), signal.SIGKILL)
                receipts.append(receipt)
            elif arguments.mode == "forecast":
                receipts.append(owner.forecast(SESSION, arguments.sequence))
            elif arguments.mode == "terminal":
                receipts.append(owner.terminal(SESSION, arguments.sequence))
            elif arguments.mode == "race":
                emit(dict(event="ready_for_concurrent_request", pid=os.getpid()))
                if sys.stdin.readline().strip() != "go":
                    raise ValueError("explicit concurrency release required")
                try:
                    receipt = owner.observe(SESSION, arguments.sequence, inputs(arguments.index, arguments.variant))
                except ValueError as exc:
                    if "already used with another kind or input" not in str(exc):
                        raise
                    emit(dict(event="worker_result", accepted=False, error=str(exc),
                              variant=arguments.variant, actual_forward_calls=counter[0],
                              snapshot=owner.snapshot(SESSION), receipts=[]))
                    return
                receipts.append(receipt)
            else:
                raise ValueError("unknown worker mode")
            emit(dict(event="worker_result", accepted=True, variant=arguments.variant,
                      actual_forward_calls=counter[0], receipts=receipts, snapshot=owner.snapshot(SESSION)))
    finally:
        Stem.step = original


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--protocol-commit", required=True)
    parser.add_argument("--mode", choices=("chunk", "forecast", "observe", "terminal", "forecast_crash_after",
                                         "observe_crash_before", "observe_crash_after", "race"), required=True)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--stop", type=int, default=12)
    parser.add_argument("--query", action="store_true")
    parser.add_argument("--sequence", type=int, default=0)
    parser.add_argument("--index", type=int, default=0)
    parser.add_argument("--variant", type=int, default=0)
    run(parser.parse_args())
