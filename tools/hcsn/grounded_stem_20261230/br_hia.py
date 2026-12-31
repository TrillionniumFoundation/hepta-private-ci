"""HIA replay for four independent role addresses. No labels or data files."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bp_hia
from compose_cell import compile_ops, SOURCE
from sv_hia import _load, _check, need

FIT = '37bcd53a750df4b184f78fcc20cf7ae98b95f5c0690a778e9eed00c67698f6c5'


def payload(which="target"):
    need(which in ("init", "target", "lex"), "mode")
    if which == "init":
        return bp_hia.payload()
    return _load("br_fit.json", FIT)[which]


def writes(which="target"):
    old, new = payload("init"), payload(which)
    updates = []
    for r in range(8):
        for j in range(16):
            if old[r][j] == new[r][j]:
                continue
            need(r == 7 and j >= 12, "address")
            updates.append((r, j, old[r][j], new[r][j]))
    return updates


def verify(weights=None, parent=None, which="target"):
    need(which in ("target", "lex"), "mode")
    w = payload(which) if weights is None else weights
    p = payload("init") if parent is None else parent
    _check(w)
    _check(p)
    need(w == payload(which) and p == payload("init"), "readback")
    back = [row[:] for row in w]
    for r, j, a, b in reversed(writes(which)):
        need(back[r][j] == b, "stale")
        back[r][j] = a
    need(back == p, "restore")
    base = bp_hia.verify(weights=parent)
    op, log = compile_ops()
    prefix = op(list(range(16)), w[3])
    observed = []
    for role in range(4):
        pos = op(prefix, w[role])
        need(pos == [12+role]*16, "routing")
        k = op(pos, w[7])
        need(k == [w[7][12+role]]*16 and 1 <= k[0] <= 12, "opcode")
        addr = op(k, [15]+list(range(15)))
        truth = op(addr, w[7])
        expect = [8 if which == "target" else 10, 4, 4, 12][role]
        need(truth == [expect]*16, "role denotation")
        observed.append((k[0], truth[0]))
    need(log["good"] == 17, "calls")
    SOURCE.check()
    return dict(vm=log, original_calls=base["operations"], roles=observed,
                weights=weights is not None, parent=parent is not None,
                updates=writes(which))


if __name__ == "__main__":
    print(json.dumps([verify(which=k) for k in ("target", "lex")], sort_keys=True))
