"""Physical readback of the one-address block-priority edit and rollback."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ip_hia
from compose_cell import compile_ops, SOURCE
from sv_hia import _load, _check, need

PIN = "8789f3417861b030984e29be3beb9d7389314f3d3f84a558e65543cbe28a4e1b"


def payload(which="planner"):
    if which == "planner":
        return _load("ix_weights.json", PIN)["planner"]
    return ip_hia.payload(which)


def restore(planner):
    _check(planner)
    need(planner == payload(), "edited payload")
    w = [row[:] for row in planner]
    w[6][11] = 1
    need(w == ip_hia.payload(), "rollback payload")
    return w


def verify(planner=None, selector=None, motor=None):
    w = payload() if planner is None else planner
    prior = ip_hia.verify(restore(w), selector, motor)
    op, log = compile_ops()
    ids = list(range(16))
    prefix = [op(ids, w[i]) for i in range(4)]
    for k in ids:
        addr = op(prefix[k // 4], w[k % 4])
        need(addr == [k] * 16, "address")
        flags = [bool(k & m) for m in (8, 4, 2, 1)]
        for row in range(4, 8):
            old = ip_hia.expected(row, *flags)
            value = 2 if row == 6 and k == 11 else old
            need(op(addr, w[row]) == [value] * 16, "edited opcode")
    need(log["good"] == 84, "edited table")
    SOURCE.check()
    return dict(reconstructed_prior=prior, edited=log, physical=planner is not None,
                address=[6, 11], before=1, after=2, calls=103 + log["good"])


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True))
