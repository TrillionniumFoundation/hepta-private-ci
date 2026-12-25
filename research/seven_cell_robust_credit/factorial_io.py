"""Replay factorial C decisions by real HIA-controlled reads; score in another process."""
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

from circuit import Circuit, HERE, digest, encode
from evaluate import require
from factorial import ACT, ALL, CONTROLS, DATA, LEARN, read
from paid import fresh, write
from panels import cpu_neighbors, vote


def prepare(folder, work):
    # Rebuild independently from the frozen split. Output order is source, seed, metric.
    visible, truth, suffix = {}, {}, bytearray()
    for i in range(len(DATA)):
        x, y, _ = read(folder, i)
        r, a, b = (len(y)*v//100 for v in (40, 65, 80))
        for seed in range(32):
            rng = np.random.default_rng(758450+100*i+seed)
            idx = rng.permutation(len(y))
            col = rng.permutation(x.shape[1])
            v = x[idx][:, col]
            lo, hi = v[:r].min(0), v[:r].max(0)
            z = np.divide(v-lo, hi-lo, where=hi>lo, out=np.zeros_like(v))
            q = np.floor(0.5+255*np.clip(z, 0, 1)).astype(np.uint8)
            k, cut = f"{i}_{seed}", len(col)//2
            visible[k] = q[:r]
            visible[k+"_y"] = y[idx[:r]]
            visible[k+"_a"] = q[r:a, :cut]
            visible[k+"_c"] = q[b:, :cut]
            visible[k+"_o"] = len(suffix)
            suffix.extend(q[b:, cut:].tobytes())
            truth[k] = y[idx[b:]]
    write(work/"features", bytes(suffix))
    fresh(work/"visible.npz", visible)
    fresh(work/"target.npz", truth)


def signed_neighbors(q, bank, metric):
    # cpu_neighbors needs signed coordinates before subtraction, including on byte input.
    return tuple(cpu_neighbors(q.astype(np.int32), bank.astype(np.int32)))[metric]


def sorted_top(q, bank, metric):
    # Full stable sort on the actual available data, independent of partial sorting.
    delta = q.astype(np.int32)[:, None]-bank[None, :]
    values = np.abs(delta) if metric == 0 else delta**2
    order = np.argsort(values.sum(2), kind="stable")[:, :7]
    return order


def serve(visible, features, libraries, lock, dest):
    pin = json.loads((HERE/"factorial_lock.json").read_bytes())
    require(digest(lock) == pin["sha256"], "frozen masks")
    masks = json.loads(lock.read_bytes())["masks"]
    api = Circuit(libraries)
    require(api.libs == pin["libraries"], "libraries")
    cases = 128+len(CONTROLS)
    # One row per (source, seed, metric, intervention, query).
    # Columns store label, bytes read and whether the full answer was used.
    with dest.open("xb", buffering=0) as out, np.load(visible) as v, features.open("rb", buffering=0) as f:
        fd = f.fileno()
        for j, (i, seed, metric) in enumerate(np.ndindex(4, 32, 2)):
            k = f"{i}_{seed}"
            bank, y, a, c = (v[k+h] for h in ("", "_y", "_a", "_c"))
            off, cut = int(v[k+"_o"]), c.shape[1]
            width = bank.shape[1]-cut
            _, ra = signed_neighbors(a, bank[:, :cut], metric)
            near, radius = signed_neighbors(c, bank[:, :cut], metric)
            pred, count = vote(y, near)
            median = int(sorted(ra)[(len(a)-1)//2])
            groups = [api.call("perceive", int(t), int(y[near[u, 0]] == pred[u]),
                               int(radius[u]), median) for u, t in enumerate(count)]
            require(len(masks[j]) == cases, "case count")
            decisions = np.zeros((cases, len(c), 3), dtype=np.uint8)
            for s, mask in enumerate(masks[j]):
                eager = s < 128 and not s & ACT
                bill = (1<<32)-1 if eager else mask
                left, paid, positions = width*len(c), bytearray(), []
                decisions[s, :, 0] = pred
                for row, group in enumerate(groups):
                    n = api.call("read_gate", bill, group, width, left)
                    choice = mask>>group & 1
                    require(n == width*int(eager or choice), "HIA delivery")
                    decisions[s, row, 1:] = n, choice
                    if n:
                        chunk = os.pread(fd, n, off+row*width)
                        require(len(chunk) == n, "short read")
                        positions.append(row)
                        paid.extend(chunk)
                        left -= n
                if positions:
                    extra = np.frombuffer(paid, dtype=np.uint8).reshape(-1, width)
                    full = np.concatenate([c[positions], extra], axis=1)
                    high, _ = vote(y, sorted_top(full, bank, metric))
                    for p, value in zip(positions, high, strict=True):
                        if decisions[s, p, 2]:
                            decisions[s, p, 0] = value
            raw = decisions.tobytes()
            require(out.write(raw) == len(raw), "prediction write")
        os.fsync(out.fileno())
    print(json.dumps(api.calls, sort_keys=True))


def score(target, result, calls):
    prior = json.loads((HERE/"factorial_scores.json").read_bytes())
    cases = 128+len(CONTROLS)
    mats = np.zeros((4, 2, cases, 4), np.int64)
    delta = np.zeros(3, np.int64)
    with np.load(target) as y, result.open("rb") as inp:
        for i, seed, m in np.ndindex(4, 32, 2):
            expected = y[f"{i}_{seed}"]
            n = len(expected)
            values = np.frombuffer(inp.read(3*n*cases), dtype=np.uint8).reshape(cases, n, 3)
            h = (values[:, :, 0] == expected).sum(1)
            b = values[:, :, 1].astype(np.int64)
            reads = (b > 0).sum(1)
            mats[i, m] += np.stack([h, reads, 16*h-reads, b.sum(1)], axis=1)
            for s in range(128):
                if not s & ACT:
                    require(np.array_equal(values[s, :, ::2], values[s|ACT, :, ::2]), "ACT semantics")
            p, q = values[ALL, :, 2], values[ALL ^ LEARN, :, 2]
            delta += [int(sum(p > q)), int(sum(p < q)), int(sum(p != q))]
        require(inp.read(1) == b"", "excess")
    require(calls["read_gate"] == cases*prior["rows"] and calls["perceive"] == prior["rows"],
            "invocations")
    require(int(delta[2]) == prior["changed_rows"], "row change")
    for i, m in np.ndindex(4, 2):
        panel = prior["panels"][DATA[i][0]+("_l1", "_l2")[m]]
        mat = mats[i, m]
        require(mat[:128, 2].tolist() == panel["scores"] and mat[ALL].tolist() == panel["full"],
                "all subsets")
        require(mat[128:, 2].tolist() == [panel["controls"][c] for c in CONTROLS], "controls")
    a = mats.sum((0, 1))
    return dict(calls=calls, output_sha256=digest(result), result_bytes=result.stat().st_size,
                cases=cases, panels=8, matches=8*cases, added_cancelled_changed=delta.tolist(),
                fields=prior["fields"][:3]+["pread_bytes"], full=a[ALL].tolist(),
                parent=a[ALL ^ LEARN].tolist(), eager=a[ALL ^ ACT].tolist(),
                total_reads=int(a[:, 1].sum()), total_pread_bytes=int(a[:, 3].sum()))


def run(folder, libraries, lock, work):
    work.mkdir(mode=0o700)
    def invoke(name, *args):
        return subprocess.check_output([sys.executable, "-B", __file__, name, *map(str, args)])
    invoke("prepare", folder, work)
    result = work/"decisions"
    calls = invoke("serve", work/"visible.npz", work/"features", libraries, lock, result)
    return score(work/"target.npz", result, json.loads(calls))


if __name__ == "__main__":
    job = {"prepare": prepare, "serve": serve, "run": run}[sys.argv[1]]
    result = job(*map(Path, sys.argv[2:]))
    if result is not None:
        print(json.dumps(result, sort_keys=True, indent=2))
