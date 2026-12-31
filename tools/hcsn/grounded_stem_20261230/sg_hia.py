"""Two 8 by 16 bank readbacks. The world coordinate update remains on the host."""
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compose_cell import SOURCE, compile_ops
from sv_hia import _load, _check, need

MOTOR = "ab7e368be22c718f839760a5dcf1b7b39dc5626351882640e38ce643b4a2affb"
SELECTOR = "19d01bb05948ed980917978ee8eec10efa714ece86320dc61fa5f1b5b6369459"
OUT = "0e7f8ee8d95b1b8e04e5360757104c39e2270174a64961d7052f68d4b5806e5b"


def payload(which="motor"):
    need(which in ("motor", "selector"), "bank")
    if which == "motor":
        return _load("sg_motor.json", MOTOR)["motor"]
    return _load("nx_fit.json", SELECTOR)["f"]["banks"][2]


def step(x, y, h, gx, gy, motor):
    _check(motor)
    need(all(type(i) is int and 0 <= i <= 3 for i in (x, y, h, gx, gy)), "state")
    def read(row, a, b):
        return motor[row][motor[b][motor[a][0]]]
    dx, dy = read(5, x, gx), read(6, y, gy)
    d = dy if dx == 4 else dx
    need(d <= 4, "axis")
    act = 3 if d == 4 else read(4, h, d)
    need(act < 4, "action")
    heading = read(7, h, act)
    need(heading < 4, "heading")
    return act, heading


def verify(motor=None, selector=None):
    m = payload() if motor is None else motor
    s = payload("selector") if selector is None else selector
    _check(m)
    _check(s)
    need(m == payload() and s == payload("selector"), "readback")
    op, log = compile_ops()
    indices = list(range(16))
    prefix = [op(indices, m[i]) for i in range(4)]
    states = [op(prefix[i//4], m[i%4]) for i in indices]
    for idx, state in enumerate(states):
        need(state == [idx]*16, "address")
        for r in range(4, 8):
            got = op(state, m[r])
            a, b = divmod(idx, 4)
            out = [[0, 2, 1, 1][(b-a) % 4], 4 if a == b else (0 if a < b else 2),
                   4 if a == b else (1 if a < b else 3), (a+[0, -1, 1, 0][b]) % 4][r-4]
            need(got == [out]*16, "row")
    j = op(op(indices, s[3]), s[0])
    code = op(j, s[7])
    truth = op(op(code, [15]+list(range(15))), s[7])
    need(code == [4]*16 and truth == [8]*16, "role")
    values = []
    for x in range(4):
        for y in range(4):
            for h in range(4):
                for gx in range(4):
                    for gy in range(4):
                        values.append(step(x, y, h, gx, gy, m))
    expected = _load("sg_check.json", OUT)
    fp = sha256(json.dumps(values, separators=(",", ":")).encode("ascii")).hexdigest()
    need(log["good"] == 89 and len(values) == 1024 and fp == expected["stepDigest"], "cross check")
    SOURCE.check()
    return dict(operations=len(values), fingerprint=fp, vm=log,
                motor=motor is not None, selector=selector is not None)


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True))
