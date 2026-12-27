"""Follow-up with a fixed prediction pair and uncertainty in A labels."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from consume import actions, score
from evaluate import native, require, THRESHOLDS, gain
from panels import cpu_neighbors, emit

FILES = {
    "banknote_authentication": "d0539aaed2139ba7a587b3e34fb345ce503ff7d5d33dbf9912d8e195ce425cb9",
    "ionosphere": "fd6dd7864b55d56dac0a1e6e24af9ccc35bf2555ac79af8ab9f3d1daa065ab83",
    "sonar": "3079c09b5d2789a0f96aff82c28e5164fafe2495c5f8da96c6c256c1bd25763f",
    "wheat-seeds": "8dbd1853a4439afc113cfe07f290422c7ce3fe48745d71f3f7eaa027cd38fd6e",
}
NAMES = ("parent", "b_threshold", "never", "always", "b_constant",
         "blind", "plain", "coarse", "label")


def generate(folder):
    batches = []
    for j, (name, pin) in enumerate(FILES.items()):
        data = (folder/(name+".csv")).read_bytes()
        require(sha256(data).hexdigest() == pin, "source")
        rows = np.loadtxt(data.splitlines(), delimiter=",", dtype=str)
        x = rows[:, :-1].astype(float)
        _, y = np.unique(rows[:, -1], return_inverse=True)
        for seed in range(32):
            out = emit(x, y, 658450+100*j+seed, cpu_neighbors, track_disagreement=True)
            batches.append([parts[:3] for parts in out])
    return np.asarray(batches, dtype="<i4").reshape(4, 32, 2, 3, 32, 5)


def choose(n, w, l, d, old, k, step):
    require(0 <= w <= w+l <= d <= n <= 4096 and old in (0, 1)
            and 0 <= k <= 4096, "bad evidence")
    unfavorable = w if old else l
    return step(n, w, l, old, min(k, d-unfavorable))


def relabel(n, w, l, d, old, k):
    # Only disagreeing predictions can change the payoff. Compute the
    # least signed benefit by sorting these rows, including double errors.
    z = [1]*w + [-1]*l + [0]*(d-w-l)
    values = sorted(((1-2*old)*g for g in z), reverse=True)
    lower = 16*(sum(values[k:])-min(d, k)) + (2*old-1)*n
    return old ^ int(lower > 0)


def fit(t, v, step):
    a, b = t[:, :4].tolist(), v[:, :4].tolist()
    parent = max(THRESHOLDS, key=lambda m: gain(a, m))
    full = 2**32-1
    selected = [parent, max(THRESHOLDS, key=lambda m: gain(b, m)),
                0, full, full if gain(b, full) > 0 else 0]
    proposed = []
    for arm in NAMES[5:]:
        width = 4 if arm == "coarse" else 1
        word = 0
        for i in range(0, 32, width):
            n, w, l, _, d = map(int, t[i:i+width].sum(0))
            old = (parent >> i) & 1
            if arm in ("blind", "plain"):
                d = n
            args = (n, w, l, d, old, int(arm != "plain"))
            bit = step(*args)
            require(bit == relabel(*args) and bit in (0, 1), "integer mismatch")
            word |= bit*((1 << width)-1) << i
        proposed.append(word)
        selected.append(word if gain(b, word) > gain(b, parent) else parent)
    return [selected, proposed]


def freeze(folder, lib, target):
    x = generate(folder)
    api = native(lib)
    rows = [fit(x[i, j, m, 0], x[i, j, m, 1], lambda *a: choose(*a, api))
            for i, j, m in np.ndindex(x.shape[:3])]
    raw = json.dumps(dict(inputs=sha256(x.tobytes()).hexdigest(),
                          library=sha256(lib.read_bytes()).hexdigest(),
                          rows=rows), separators=(",", ":"), sort_keys=True).encode()
    with (target/"actions.json").open("xb") as f:
        f.write(raw)
    with (target/"counts.npy").open("xb") as f:
        np.save(f, x, allow_pickle=False)
    print(sha256(raw).hexdigest())


def report(folder, pin):
    raw = (folder/"actions.json").read_bytes()
    require(sha256(raw).hexdigest() == pin, "action lock")
    payload = json.loads(raw)
    x = np.load(folder/"counts.npy", allow_pickle=False)
    require(x.shape == (4, 32, 2, 3, 32, 5)
            and sha256(x.tobytes()).hexdigest() == payload["inputs"], "counts")
    panels = {}
    for idx, record in zip(np.ndindex(x.shape[:3]), payload["rows"], strict=True):
        a, b, c = x[idx]
        require(fit(a, b, relabel) == record, "action replay")
        i, _, m = idx
        key = tuple(FILES)[i]+("_l1", "_l2")[m]
        panel = panels.setdefault(key, dict(rows=0, training_reads=0, arms={}))
        panel["rows"] += int(c[:, 0].sum())
        panel["training_reads"] += int(a[:, 0].sum()+b[:, 0].sum())
        selected, proposals = record
        for j, arm in enumerate(NAMES):
            mask = actions(selected[j])
            vec = score(c[:, :4], mask)
            vec.append(int(c[:, 0] @ (mask ^ actions(selected[0]))))
            if j >= 5:
                vec.extend([int(proposals[j-5] != selected[0]), int(selected[j] != selected[0])])
            prior = panel["arms"].get(arm, [0]*len(vec))
            panel["arms"][arm] = [a+b for a, b in zip(prior, vec, strict=True)]
    passed = [k for k, v in panels.items() if all(
        v["arms"]["label"][2] > v["arms"][r][2] for r in NAMES[:-1])]
    return dict(pin=pin, inputs=payload["inputs"], library=payload["library"],
                fields=["correct", "buys", "net", "changed", "proposed", "adopted"],
                panels=panels, passed=passed, all_pass=len(passed) == 8)


if __name__ == "__main__":
    if sys.argv[1] == "freeze":
        freeze(*map(Path, sys.argv[2:]))
    elif sys.argv[1] == "report":
        print(json.dumps(report(Path(sys.argv[2]), sys.argv[3]), sort_keys=True, indent=2))
    else:
        raise SystemExit("expected freeze or report")
