"""Re-run three locked policies with separate preparation, routing and I/O."""
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

from evaluate import MAX, require
from labels import FILES, NAMES
from panels import vote

HERE = Path(__file__).resolve().parent
ARMS = ("parent", "plain", "label")


def write(path, data):
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def fresh(path, items):
    with path.open("xb") as f:
        np.savez(f, **items)


def prepare(folder, out):
    visible, truth = {}, {}
    payload = bytearray()
    for i, (name, h) in enumerate(FILES.items()):
        raw = (folder/(name+".csv")).read_bytes()
        require(sha256(raw).hexdigest() == h, "dataset")
        data = np.loadtxt(raw.splitlines(), delimiter=",", dtype=str)
        x = data[:, :-1].astype(float)
        y = np.unique(data[:, -1], return_inverse=True)[1].astype(np.uint8)
        ref, a, b = (len(x)*p//100 for p in [40, 65, 80])
        cut = x.shape[1]//2
        for seed in range(32):
            rng = np.random.default_rng(658450+100*i+seed)
            rows = rng.permutation(len(x))
            z = x[rows][:, rng.permutation(x.shape[1])]
            scaled = z-z[:ref].min(0)
            span = scaled[:ref].max(0)
            z = np.divide(scaled, span, out=np.zeros_like(scaled), where=span>0)
            z = np.floor(np.clip(z, 0, 1)*255+0.5).astype(np.uint8)
            key = f"{i}_{seed}"
            visible[key] = z[:ref]
            visible[key+"_y"] = y[rows[:ref]]
            visible[key+"_a"] = z[ref:a, :cut]
            visible[key+"_c"] = z[b:, :cut]
            visible[key+"_offset"] = np.int64(len(payload))
            payload.extend(z[b:, cut:].tobytes())
            truth[key] = y[rows[b:]]
    fresh(out/"visible.npz", visible)
    fresh(out/"answers.npz", truth)
    write(out/"features.bin", payload)


def neighbors(q, bank, metric):
    diff = q.astype(np.int32)[:, None]-bank[None]
    dist = (np.abs(diff) if metric == 0 else diff*diff).sum(2)
    # Unique integer keys permit a partial sort independent of tie ordering.
    ordered = dist*len(bank)+np.arange(len(bank))
    idx = np.argpartition(ordered, 6, axis=1)[:, :7]
    keys = np.take_along_axis(ordered, idx, 1)
    near = np.take_along_axis(idx, np.argsort(keys, axis=1), 1)
    return near, keys.max(axis=1)//len(bank)


def gate(lib):
    api = ctypes.CDLL(str(lib.resolve())).read_gate
    api.argtypes = [ctypes.c_uint64]*4
    api.restype = ctypes.c_uint64
    return api


def plan(visible, ledger, lib, arm, dest, *readback):
    locked = json.loads((HERE/"locks.json").read_bytes())["labels"]
    raw = ledger.read_bytes()
    require(sha256(raw).hexdigest() == locked["actions_sha256"], "lock")
    masks = json.loads(raw)["rows"]
    native = None
    if readback:
        rows, digest = readback
        material = rows.read_bytes()
        require(arm == "label" and sha256(material).hexdigest() == str(digest), "native binding")
        native = json.loads(material)
        require(len(native) == 256, "native coverage")
    api = gate(lib)
    orders = []
    with np.load(visible) as v:
        for j, (i, seed, metric) in enumerate(np.ndindex(4, 32, 2)):
            k = f"{i}_{seed}"
            bank, y = v[k], v[k+"_y"]
            a, c = v[k+"_a"], v[k+"_c"]
            cut = c.shape[1]
            width = bank.shape[1]-cut
            _, radius = neighbors(a, bank[:, :cut], metric)
            median = np.sort(radius)[(len(a)-1)//2]
            near, r = neighbors(c, bank[:, :cut], metric)
            pred, count = vote(y, near)
            group = 4*count + 2*(y[near[:, 0]] == pred) + (r > median)
            mask = masks[j][0][NAMES.index(arm)]
            if native is not None:
                row = native[j]
                pairs = row["groups"]
                require(row["task"] == j and row["rows"] == len(c) and
                        len(dict(pairs)) == len(pairs) and set(group.tolist()) <= set(dict(pairs)),
                        "native group coverage")
                require(all(type(g) is int and 0 <= g < 32 and type(bit) is int
                            and bit == (mask >> g) & 1 for g, bit in pairs), "native disagreement")
                # Final read decisions come from the reopened CLI outputs.
                mask = sum(bit << g for g, bit in pairs)
            remaining = len(c)*width
            selected = []
            for row, g in enumerate(group.tolist()):
                amount = api(mask, g, width, remaining)
                require(amount != MAX and amount == width*((mask >> g) & 1), "request")
                if amount:
                    selected.append(row)
                    remaining -= amount
            if native is not None:
                require(len(selected) == native[j]["reads"], "native read tally")
            orders.append([k, metric, int(v[k+"_offset"]), width, pred.tolist(), selected])
    write(dest, json.dumps(orders, separators=(",", ":")).encode())


def provide(features, orders, delivered):
    # Reserve a new output before the first read. A failed or interrupted run
    # leaves this name occupied. No automatic repetition of paid reads.
    with delivered.open("xb", buffering=0) as f, features.open("rb", buffering=0) as src:
        for _, _, offset, width, pred, selected in json.loads(orders.read_bytes()):
            require(selected == sorted(set(selected)) and 0 < width <= 64, "selection")
            for row in selected:
                require(0 <= row < len(pred), "row")
                chunk = os.pread(src.fileno(), width, offset+row*width)
                require(len(chunk) == width and f.write(chunk) == width, "short delivery")
        os.fsync(f.fileno())


def predict(visible, orders, delivered, result):
    raw = delivered.read_bytes()
    position = 0
    predictions = []
    with np.load(visible) as v:
        for k, m, offset, width, pred, selected in json.loads(orders.read_bytes()):
            c, bank = v[k+"_c"], v[k]
            require(len(c) == len(pred) and int(v[k+"_offset"]) == offset
                    and c.shape[1]+width == bank.shape[1], "layout")
            if selected:
                end = position+width*len(selected)
                suffix = np.frombuffer(raw[position:end], np.uint8).reshape(len(selected), width)
                full = np.concatenate((c[selected], suffix), axis=1)
                near, _ = neighbors(full, bank, m)
                labels, _ = vote(v[k+"_y"], near)
                for idx, value in zip(selected, labels.tolist(), strict=True):
                    pred[idx] = value
                position = end
            predictions.append([k, m, pred, len(selected), len(selected)*len(bank)])
    require(position == len(raw), "trailing bytes")
    write(result, json.dumps(predictions, separators=(",", ":")).encode())


def score(answers, result, arm):
    expected = json.loads((HERE/"label_scores.json").read_bytes())["panels"]
    totals = {}
    with np.load(answers) as y:
        for (i, seed, m), row in zip(np.ndindex(4, 32, 2), json.loads(result.read_bytes()), strict=True):
            key, metric, pred, paid, distances = row
            require(key == f"{i}_{seed}" and m == metric and len(pred) == len(y[key]), "alignment")
            hits = int(np.count_nonzero(y[key] == pred))
            label = tuple(FILES)[i]+("_l1", "_l2")[m]
            totals.setdefault(label, np.zeros(5, np.int64))
            totals[label] += [hits, paid, 16*hits-paid, distances, len(pred)]
    for key, vec in totals.items():
        require(vec[:3].tolist() == expected[key]["arms"][arm][:3]
                and vec[4] == expected[key]["rows"], "scoring mismatch")
    print(json.dumps({k: v.tolist() for k, v in totals.items()}, sort_keys=True))


def run(folder, ledger, lib, output):
    out = output.resolve()
    out.mkdir(mode=0o700)
    paths = [out/name for name in ["visible.npz", "answers.npz", "features.bin"]]
    visible, answers, features = paths
    report = dict(timing={}, arms={}, library=sha256(lib.read_bytes()).hexdigest())

    def job(name, *args):
        start = time.perf_counter()
        result = subprocess.run([sys.executable, "-B", __file__, name, *map(str, args)],
                                check=True, stdout=subprocess.PIPE)
        report["timing"].setdefault(name, []).append(round(time.perf_counter()-start, 6))
        return result.stdout

    job("prepare", folder, out)
    report["prepared_bytes"] = {path.name: path.stat().st_size for path in paths}
    for arm in ARMS:
        orders, delivery, result = [out/(arm+ext) for ext in (".order", ".bin", ".out")]
        job("plan", visible, ledger, lib, arm, orders)
        job("provide", features, orders, delivery)
        job("predict", visible, orders, delivery, result)
        rows = json.loads(job("score", answers, result, arm))
        report["arms"][arm] = dict(
            totals=np.sum(list(rows.values()), axis=0).tolist(), panels=rows,
            suffix_bytes=delivery.stat().st_size, order_sha256=sha256(orders.read_bytes()).hexdigest(),
            delivered_sha256=sha256(delivery.read_bytes()).hexdigest(),
            prediction_sha256=sha256(result.read_bytes()).hexdigest())
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    name, args = sys.argv[1], sys.argv[2:]
    functions = {"prepare": prepare, "plan": plan, "provide": provide,
                 "predict": predict, "score": score, "run": run}
    functions[name](*(s if s in ARMS else Path(s) for s in args))
