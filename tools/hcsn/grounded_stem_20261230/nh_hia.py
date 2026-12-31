"""HIA V9 supervised edits from anonymous count histograms and the live bank."""
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from meta_physical import VM, SOURCE, need
from sv_hia import _check, _load
import bp_hia

GRAPH = "fd36d449cc2c08910ab570120d37b05a11210fdad0dd2662a4e09f2fa63ea9cf"
HIST = "5a1d82fed66a343c3f1507d41afa1a040c032fd383c01bf63c80cd92fba512dd"


def initial():
    w = bp_hia.payload()
    w[7][12:] = [3, 6, 6, 2]
    return w


def engine():
    raw = (HERE / "nh_graph.json").read_bytes()
    need(sha256(raw).hexdigest() == GRAPH and raw.endswith(b"\n"), "graph")
    blob = raw[:-1]
    obj = VM.verify_program(blob)
    need(obj.canonical_bytes == blob, "canonical")
    log = dict(graph=obj.sha256, steps=0, calls=0, bounds=0)

    def call(name, values, deny=False):
        need(all(type(v) is int for v in values), "word type")
        try:
            r = VM.execute_program(obj, name, list(values), max_steps=512)
        except Exception as err:
            need(deny and getattr(err, "code", None) == "bounds", str(err)[:120])
            log["bounds"] += 1
            return None
        need(not deny and r["status"] == "returned" and r["word_bits"] == 64
             and r["program_sha256"] == obj.sha256, "execution")
        log["calls"] += 1
        log["steps"] += r["steps"]
        return list(r["values"])

    return call, log


def fingerprint(weights):
    _check(weights)
    return sha256(bytes(t for row in weights for t in row)).hexdigest()


def _propose(stage, weights, data, rows):
    _check(weights)
    need(type(stage) is int and stage in (0, 1), "phase")
    base = initial()
    a, e = weights[7][12], weights[7][15]
    base[7][12], base[7][15] = a, e
    need(base == weights, "other addresses")
    call, log = engine()
    valid, old = call("origin", [stage, a, e])
    need(valid == 1 and old in (0, 4), "origin")
    sums = {}
    for t in (["A"] if stage == 0 else ["A", "B"]):
        sums[t] = []
        for grouped in data[t][old // 4]:
            state = [0]*6
            for group in grouped:
                ok, *state = call("merge", state + group)
                need(ok == 1, "invalid aggregate")
            need(state[-1] == rows[t], "sample count")
            sums[t].append(state)
        need(len(sums[t]) == 8 and sums[t][old][:5] == [0]*5, "self")
    score = [old, 0, 0, 0]
    for j, state in enumerate(sums["A" if stage == 0 else "B"]):
        args = [stage, old, j] + state[:5] + [sums["A"][j][0]] + score
        score = call("prefer", args)
    ok, active, row, col, before, after = call("patch", [stage, a, e, score[0]])
    need(ok == 1 and row == 7 and col == [12, 15][stage] and weights[row][col] == before
         and active == int(before != after), "write")
    SOURCE.check()
    return dict(active=bool(active), row=row, col=col, before=before, after=after,
                parent=fingerprint(weights), selected=score[0], worst=score[1], gain=score[2], loss=score[3], log=log)


def propose(stage, weights):
    """Compute a conditional write. The caller applies it only to the same readback."""
    return _propose(stage, weights, _load("nh_feedback.json", HIST), {"A": 400, "B": 405})


def apply(weights, action):
    _check(weights)
    w = [r[:] for r in weights]
    a = action
    need(fingerprint(weights) == a["parent"] and a["row"] == 7 and a["col"] in (12, 15) and w[7][a["col"]] == a["before"]
         and a["active"] == (a["before"] != a["after"]), "stale")
    w[7][a["col"]] = a["after"]
    _check(w)
    return w


def controls():
    call, log = engine()
    for name, args in (("origin", [0, 3, 11]), ("origin", [2, 3, 2]), ("origin", [1, 5, 2]),
                       ("merge", [0]*6+[1, 0, 0, 0, 0]), ("patch", [0, 3, 11, 4])):
        call(name, args, True)
    need(call("origin", [0, 4, 2])[0] == 0 and call("patch", [1, 4, 2, 3])[0] == 0, "state")
    need(call("merge", [0]*6+[2, 2, 2, 1, 2])[0] == 0, "impossible paired counts")
    # Six synthetic sentence groups. Two squares, no circles. Same inputs for both origins.
    synthetic = dict(A=[[[[1, 1, 1, 0, 400]] for _ in range(8)] for _ in range(2)],
                     B=[[[[1, 0, int(i in (5, 7)), 0, 6]] for i in range(8)] for _ in range(2)])
    outcomes = []
    for role in (3, 4):
        w = initial()
        w[7][12] = role
        a = _propose(1, w, synthetic, {"A": 400, "B": 6})
        outcomes.append([a["active"], a["after"]])
    need(outcomes == [[False, 2], [True, 5]], "readback does not affect action")
    return dict(log=log, outcomes=outcomes)


def verify(weights=None, parent=None, first=None):
    base = initial() if parent is None else parent
    a = propose(0, base)
    mid = apply(base, a) if first is None else first
    need(mid == apply(base, a), "first readback")
    b = propose(1, mid)
    child = apply(mid, b) if weights is None else weights
    need(child == apply(mid, b), "second readback")
    # Only after both actions, open the independent pre-existing fit verifier.
    import na_hia
    snapshot = na_hia.verify(weights=weights, parent=parent, first=first)
    need([base, mid, child] == [na_hia.payload(k) for k in ("still", "first", "second")], "replay")
    return dict(actions=[a, b], snapshot=snapshot, controls=controls())


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True))
