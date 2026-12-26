"""Observe original Python call boundaries; no synthetic charges replace calls."""
from contextlib import contextmanager
import sys


@contextmanager
def trace_calls(reference, cohort_count):
    q, dep = reference.dep.q, reference.dep
    functions = {
        dep.physical.prepare: "encoder_prepare",
        q.initial_state: "initial_state",
        q.step: "qvi_step",
        q.pullback: "qvi_reverse_segment",
        q.initial_pullback: "initial_reverse",
        reference.core.actor: "actor",
        reference.signal.FrozenVisibleKernel.evaluate: "innovation_kernel",
        reference.signal.FrozenVisibleKernel.pullback: "innovation_kernel_reverse",
        dep.terminal.terminal: "terminal_score",
        dep.terminal.pullback: "terminal_reverse",
        dep.adapter.forward: "implicit_backup",
        dep.adapter.pullback: "implicit_reverse",
    }
    codes = {fn.__code__:name for fn,name in functions.items()}
    rows = {name:{"attempted":0,"completed":0,"attempted_examples":0,"completed_examples":0}
            for name in codes.values()}
    prefix = {"counts":rows,"last_completed_state":None,
              "scope":"exposed original Python call boundaries; no hardware-time certificate"}
    previous = sys.getprofile()
    if previous is not None:
        raise ValueError("A fresh unprofiled worker is required")
    def observer(frame,event,result):
        name = codes.get(frame.f_code)
        if name is None:
            return
        row = rows[name]
        if event == "call":
            row["attempted"] += 1
            row["attempted_examples"] += cohort_count
        elif event == "return" and result is not None:
            row["completed"] += 1
            row["completed_examples"] += cohort_count
            if name == "initial_state":
                prefix["last_completed_state"] = result
            elif name == "qvi_step":
                prefix["last_completed_state"] = result.state
    sys.setprofile(observer)
    try:
        yield prefix
    finally:
        sys.setprofile(previous)


def public_counts(prefix):
    return {"scope":prefix["scope"],"counts":{k:dict(v) for k,v in prefix["counts"].items()}}
