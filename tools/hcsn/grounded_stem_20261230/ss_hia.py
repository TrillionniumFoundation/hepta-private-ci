"""Replay size extrema on the existing motor and selector, without changing either bank."""
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sg_hia
from sg_hia import payload, step
from compose_cell import compile_ops, SOURCE
from sv_hia import _load, need

OUT = "a5ec77ca91f4b89824f1a0675e7c35772e3403d444ff6083209daa224134ebf9"


def verify(motor=None, selector=None):
    original = sg_hia.verify(motor=motor, selector=selector)
    m = payload("motor") if motor is None else motor
    s = payload("selector") if selector is None else selector
    op, log = compile_ops()
    indices = list(range(16))
    prefix = [op(indices, m[i]) for i in range(4)]
    compare = []
    for j in indices:
        a, b = divmod(j, 4)
        observed = op(op(prefix[a], m[b]), m[5])
        need(observed == [4 if a == b else 0 if a < b else 2]*16, "size comparator")
        compare.append(observed[0])
    col = op(op(indices, s[3]), s[3])
    code = op(col, s[7])
    truth = op(op(code, [15]+list(range(15))), s[7])
    need(code == [11]*16 and truth == [6]*16, "extreme")
    chosen = []
    for n in range(81):
        sizes = [i for i in range(4) for _ in range(n//(3**i) % 3)]
        for bad in (2, 0):
            keep = []
            if len(set(sizes)) >= 2:
                for i, v in enumerate(sizes):
                    undominated = all(compare[v*4+t] != bad for t in sizes)
                    if (truth[0] >> (2*int(undominated))) & 1:
                        keep.append(i)
            chosen.append(keep[0] if len(keep) == 1 else -1)
    expected = _load("ss_check.json", OUT)
    fp = sha256(json.dumps(chosen, separators=(",", ":")).encode("ascii")).hexdigest()
    need(log["good"] == 41 and len(chosen) == 162 and fp == expected["indices"], "enumeration")
    SOURCE.check()
    return dict(original=original, size_vm=log, combinations=len(chosen), fingerprint=fp)


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True))
