"""Independent HIA readback of the old, first and second role masks."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import br_hia
from compose_cell import compile_ops, SOURCE
from sv_hia import _load, _check, need

FIT = "9cf64c5999268a1f0b301bbbae719d19e6670a6bc854032c98502b7af87166d7"


def data():
    return _load("na_fit.json", FIT)


def payload(which="second"):
    f = data()
    need(which in f["methods"], "mode")
    return f["banks"][f["methods"].index(which)]


def writes():
    w = payload("still")
    out = []
    for j, entries in enumerate(data()["log"]):
        need(len(entries) <= 1, "step cap")
        for r, k, prev, post in entries:
            need(r == 7 and k == [12, 15][j] and w[r][k] == prev and prev != post, "stale")
            out.append((r, k, prev, post))
            w[r][k] = post
        need(w == payload(["first", "second"][j]), "stage")
    return out


def verify(weights=None, parent=None, first=None):
    banks = []
    for label, actual in zip(("still", "first", "second"), (parent, first, weights)):
        w = actual if actual is not None else payload(label)
        _check(w)
        need(w == payload(label), "readback")
        banks.append(w)
    root = br_hia.verify(weights=parent, which="lex")
    journal = writes()
    restored = [r[:] for r in banks[-1]]
    for r, j, a, b in reversed(journal):
        need(restored[r][j] == b, "inverse")
        restored[r][j] = a
    need(restored == banks[0], "restoration")
    compose, log = compile_ops()
    summaries = []
    for w in banks:
        prefix = compose(list(range(16)), w[3])
        masks = []
        for r in range(4):
            idx = compose(prefix, w[r])
            key = compose(idx, w[7])
            need(idx == [12+r]*16 and key == [w[7][12+r]]*16, "address")
            addr = compose(key, [15]+list(range(15)))
            truth = compose(addr, w[7])
            need(truth == [truth[0]]*16, "state")
            masks.append(truth[0])
        a, end = w[7][12], w[7][15]
        need(a in (3, 4) and end in (2, 5, 6, 11), "old support")
        need(masks[:3] == [10 if a == 3 else 8, 4, 4], "role")
        need((masks[3] & 5) == 4, "historical endpoint")
        separate = bool(masks[3] & 2)
        uniform = not bool(masks[3] & 8)
        need(separate == (end in (5, 11)) and uniform == (end in (6, 11)), "scope")
        summaries.append(dict(masks=masks, separate=separate, uniform=uniform))
    need(log["good"] == 51, "calls")
    SOURCE.check()
    return dict(root=root, updates=journal, stages=summaries, vm=log,
                readbacks=[w is not None for w in (parent, first, weights)])


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True))
