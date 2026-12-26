"""Execute learned sparse routing with an HIA ELF object, reading the second field on demand."""
from pathlib import Path
import json
import sys
import tempfile
from time import perf_counter_ns
import numpy as np

from native_head import compile_head
from unknown_api import HERE, KEYS, MODELS, Q, SCALE, digest, load, need
from unknown_features import WIDTH, block, compound
from unknown_fit import ADJ

BOUND = 8*Q


def packet(x, w, multiple, mode, route):
    n, d = x.shape
    need(type(mode) is int and mode in range(3) and len(route) == 4 and
         all(type(e) is int and e in range(3) for e in route), "routing")
    need(2 <= n <= 4 and d == (32 if mode == 0 else 64) and w.shape == (d,), "dimensions")
    need(x.dtype == np.int64 and np.all((x >= 0) & (x <= SCALE)) and w.dtype == np.int64
         and np.all((w >= -BOUND) & (w <= BOUND)), "bounds")
    features = np.zeros((4, 64), dtype=np.uint8)
    values = np.full(64, BOUND, dtype="<u4")
    features[:n, :d] = x
    values[:d] = w+BOUND
    return bytes([193, n, mode, int(multiple), *route])+values.tobytes()+features.tobytes()


def invoke(kernel, x, heads, model, multi, table):
    weight = np.array(heads[model], dtype=np.int64)
    buf = packet(x, weight, multi, ADJ.index(model), table)
    status, (winner, follow, box) = kernel.call(buf, 3)
    need(status == 0 and winner < len(x) and follow in range(3) and box in range(4), "native result")
    return int(winner), int(follow), int(box)


def dispatch(kernel, prompt, spec, swap=False):
    links = [ADJ.index(item["selected"]) for item in spec["selection"]]
    if swap:
        links = [3-x if x else 0 for x in links]
    words = block(prompt, "N")
    multi = compound(prompt.question)
    choice, next_mode, bucket = invoke(kernel, words, spec["heads"], "N", multi, links)
    use = ADJ[next_mode]
    if next_mode:
        other = block(prompt, use[1])
        choice, stop, _ = invoke(kernel, np.c_[words, other], spec["heads"], use, multi, links)
        need(stop == 0, "unexpected third request")
    return choice, bucket, use


def edge_tests(kernel):
    rng = np.random.default_rng(723)
    inputs = []
    for i in range(384):
        mode = i % 3
        dim = 64 if mode else 32
        x = rng.integers(0, SCALE+1, size=(2+i%3+(i//3 % 2 if i%3 == 0 else 0), dim))
        w = rng.integers(-BOUND, BOUND+1, size=dim)
        if i % 11 == 0:
            x[:] = x[0]
        if i % 23 == 0:
            w[:] = -BOUND
        inputs.append((x, w, i % 2, mode))
    for diff in (-1, 0, 1):
        for sign in (-1, 1):
            x = np.zeros((4, 32), dtype=np.int64)
            x[3, :3] = (1, 1, 1)
            w = np.zeros(32, dtype=np.int64)
            w[:3] = (sign*BOUND, sign*BOUND, sign*diff)
            if sign == -1:
                x = SCALE-x
            inputs.append((x, w, 1, 0))
    table = [1, 2, 0, 1]
    for x, w, multi, mode in inputs:
        wire = packet(x, w, multi, mode, table)
        z = x @ w
        best = np.sort(z)
        zone = 2*multi+int(best[-1]-best[-2] >= SCALE*Q//4)
        expected = bytes([int(z.argmax()), 0 if mode else table[zone], zone])
        status, answer = kernel.call(wire, 3)
        need(status == 0 and answer == expected, "integer mismatch")
    bad = [(wire[1:], 3, 100), (wire, 2, 100)]
    for at, value, code in ((0, 0, 101), (1, 5, 101), (2, 3, 101), (3, 2, 101),
                            (7, 3, 101), (11, 255, 102), (264, 65, 102)):
        bad.append((wire[:at]+bytes([value])+wire[at+1:], 3, code))
    for buf, n, code in bad:
        status, answer = kernel.call(buf, n)
        need(status == code and answer == bytes([165])*n, "error output")
    return dict(comparisons=len(inputs), rejections=len(bad))


def run(folder, root, compiler, tmp):
    kernel, info = compile_head(root, compiler, tmp, 64, generator=lambda _: (HERE/"unknown_route.hepta").read_bytes())
    report = dict(native=info, edges=edge_tests(kernel))
    lock = json.loads((HERE/"unknown_lock.json").read_bytes())
    expected = json.loads((HERE/"unknown_score.json").read_bytes())
    data = load(folder)
    timing = {}
    for label in ("gate", "swap"):
        records = []
        start = perf_counter_ns()
        for row in data:
            result = dispatch(kernel, row.prompt, lock[row.fold], label == "swap")
            records.append(result)
        timing[label] = perf_counter_ns()-start
        for i, (win, group, used) in enumerate(records):
            zone, target = expected["routing"][i][-2:]
            if label == "swap":
                target = {"ND": "NP", "NP": "ND", "N": "N"}[target]
            need(win == expected["decisions"][label][i] and group == zone and used == target,
                 "route differs")
        calls = sum(len(v[2]) for v in records)
        report[label] = dict(check=digest(records), cases=len(records), reads=calls, calls=calls,
                             input_bytes=520*calls, output_bytes=3*calls,
                             candidates_by_field={c: sum(len(r.prompt.options) for r, rec in zip(data, records)
                                                        if c in rec[2]) for c in KEYS})
    return report, timing


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        report, timing = run(*map(Path, sys.argv[1:]), Path(tmp))
    print(json.dumps(report, sort_keys=True, indent=2))
    print(json.dumps(timing, sort_keys=True), file=sys.stderr)
