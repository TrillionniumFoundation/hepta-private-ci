"""Post-hoc first-round conditional execution. No input corpus is copied."""
import csv
import hashlib
import json
from pathlib import Path
import sys
import time
import types

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[3]).resolve() if len(sys.argv) > 3 else HERE.parent
sys.path.insert(0, str(ROOT / "transfer"))
import data
import evaluate
from policy import choose

CLOCK = time.perf_counter_ns
MODES = ("cheap", "gap", "same", "pool", "paid", "samefree", "poolfree",
         "random", "samefull", "poolfull")
OFFLINE = {"random", "samefull", "poolfull"}


def pocket(path):
    raw = path.read_bytes()
    git_id = hashlib.sha1(b"blob " + str(len(raw)).encode() + bytes(1) + raw)
    assert git_id.hexdigest() == "0b71858bfb9c0d8d02c5eb0b692d8b788af342e3"
    pk = types.ModuleType("pocketflow")
    exec(compile(raw, "pocketflow.py", "exec"), pk.__dict__)

    class Route(pk.Node):
        def post(self, s, *rest):
            if s["buy"]:
                return "rerank"
            s["answer"] = s["docs"][0]
            return "finish"

    class Pay(pk.Node):
        def post(self, s, *rest):
            s["answer"] = s["tool"].rerank(s["query"], s["docs"])

    node = Route()
    node - "rerank" >> Pay()
    node - "finish" >> pk.Node()
    return pk.Flow(node)


def route(mode, x, weights, seen, used, fixed):
    if mode in OFFLINE:
        return fixed, 0
    if mode in ("cheap", "paid"):
        return [int(mode == "paid")] * len(x), 0
    base = (x[:, 0] <= 52698).astype(int)
    if mode == "gap":
        return base.tolist(), 0
    scores = evaluate.predict(weights[mode[:4]], x)
    room = len(x) if mode.endswith("free") else seen // 40 - used
    acts, swaps, gain = choose(list(zip(scores, base)), room)
    assert 0 <= swaps <= room and sum(acts) == sum(base) and gain >= 0
    return list(map(int, acts)), swaps


def batch(tool, flow, requests, mode, weights, seen, used, fixed):
    start = CLOCK()
    sensed = [tool.cheap(q, ids) for q, ids in requests]
    x = np.asarray([row[0] for row in sensed])
    sensed_at = CLOCK()
    buys, swaps = route(mode, x, weights, seen, used, fixed)
    routed_at = CLOCK()
    answers, elapsed, calls = [], [], []
    for (q, _), (_, docs), buy in zip(requests, sensed, buys, strict=True):
        before = tool.calls
        if flow is None:
            ans = tool.rerank(q, docs) if buy else docs[0]
        else:
            state = dict(tool=tool, query=q, docs=docs, buy=buy)
            flow.run(state)
            ans = state["answer"]
        elapsed.append(CLOCK() - start)
        answers.append(ans)
        calls.append(tool.calls - before)
    assert calls == buys
    return x, calls, swaps, answers, elapsed, sensed_at - start, routed_at - sensed_at


def run(folder, task):
    data.check(folder)
    dispatch = pocket(folder / "pocketflow.py")
    docs, tasks, stats = data.load(folder, task)
    tool = data.Tool(docs)
    requests = [(q, ids) for _, q, _, ids, _ in tasks]
    truth = [{tool.idx[k] for k in good} for _, _, _, _, good in tasks]
    a = evaluate.read(task)
    assert len(a) == len(tasks) == stats["scored"]
    assert stats == json.loads((data.p / (task + "test.json")).read_text())
    weights = {key: evaluate.model(key) for key in ("same", "pool")}
    x0 = evaluate.features(a)
    plans = evaluate.routes(x0)
    assert set(MODES) == set(plans)
    reference = {r["method"]: r for r in csv.DictReader((data.p / "scores.csv").open())
                 if r["task"] == task}
    names = list(reference["gap"])
    for row in evaluate.score(task, a, plans):
        assert dict(zip(names, map(str, row))) == reference[row[1]], row
    print(task, stats, "verified all original score rows", flush=True)
    hashes = {}
    order = [(m, engine) for m in MODES for engine in ("direct", "pocket")]
    with (HERE / (task + ".csv")).open("w") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow("task mode engine rep batch n calls hits swaps cheap_ns route_ns batch_ns "
                     "actions success answers_sha completion_ns".split())
        for rep in (0, 1):
            for mode, engine in (order if rep == 0 else reversed(order)):
                flow = dispatch if engine == "pocket" else None
                answers, bits, wins = [], [], []
                used = 0
                for i in range(0, len(requests), 64):
                    chunk = requests[i:i + 64]
                    end = i + len(chunk)
                    fixed = plans[mode][i:end].tolist() if mode in OFFLINE else None
                    result = batch(tool, flow, chunk, mode, weights, end, used, fixed)
                    x, b, swaps, pred, timings, cheap, route_time = result
                    used += swaps
                    assert np.array_equal(x, x0[i:end])
                    assert np.array_equal(b, plans[mode][i:end])
                    good = [int(y in truth[j]) for j, y in enumerate(pred, start=i)]
                    assert np.array_equal(good, np.where(b, a["paid"][i:end], a["cheap"][i:end]))
                    out.writerow([task, mode, engine, rep, i // 64, len(b), sum(b), sum(good),
                                  swaps, cheap, route_time, timings[-1], "".join(map(str, b)),
                                  "".join(map(str, good)),
                                  hashlib.sha256(np.asarray(pred, dtype="<u4").tobytes()).hexdigest(),
                                  " ".join(map(str, timings))])
                    bits.extend(b)
                    wins.extend(good)
                    answers.extend(pred)
                expected = reference[mode]
                digest = hashlib.sha256(np.asarray(answers, dtype="<u4").tobytes()).hexdigest()
                assert hashes.setdefault(mode, digest) == digest
                assert hashlib.sha256(bytes(bits)).hexdigest() == expected["sha"]
                assert sum(wins) == int(expected["hit"]) and sum(bits) == int(expected["buys"])
                print(task, mode, engine, rep, sum(bits), sum(wins), digest, flush=True)
                f.flush()
    assert tool.calls == 4 * sum(int(r["buys"]) for r in reference.values())


if __name__ == "__main__":
    assert __debug__
    run(Path(sys.argv[1]).resolve(), sys.argv[2])
