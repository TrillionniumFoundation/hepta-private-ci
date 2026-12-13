"""Offline checks, timing quantiles and price sensitivity using only public aggregates."""
from collections import defaultdict
from pathlib import Path
import csv
import hashlib
import io
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "transfer"
OFFLINE = {"random", "samefull", "poolfull"}
TASKS = ("wiki", "ins", "code")


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def export(name, fields, rows):
    stream = io.StringIO()
    w = csv.writer(stream, lineterminator="\n")
    w.writerow(fields.split())
    w.writerows(rows)
    b = stream.getvalue().encode()
    if "--write" in sys.argv:
        (HERE / name).write_bytes(b)
    else:
        assert (HERE / name).read_bytes() == b, name


def quantiles(values):
    # Linear interpolation between adjacent order statistics, rounded to ns.
    v = sorted(values)
    result = []
    for p in (50, 95, 99, 100):
        i, r = divmod((len(v) - 1) * p, 100)
        result.append(round((v[i] * (100-r) + v[min(i+1, len(v)-1)] * r) / 100))
    return result


def verify():
    source = read(BASE / "scores.csv")
    ref = {(r["task"], r["method"]): r for r in source}
    assert len(source) == len(ref) == 30
    values = defaultdict(list)
    lookup = {}
    for tag in TASKS:
        lookup[tag] = read(BASE / (tag + "test.csv"))
        for r in read(HERE / (tag + ".csv")):
            assert r["task"] == tag
            values[tag, r["mode"], r["engine"], int(r["rep"])].append(r)
    assert set(values) == {(task, mode, engine, rep) for task, mode in ref
                           for engine in ("direct", "pocket") for rep in (0, 1)}
    results, curve, price = [], [], []
    shared = {}
    for key, data in sorted(values.items()):
        task, mode, engine, rep = key
        expected = ref[task, mode]
        raw = lookup[task]
        n = len(raw)
        assert n == int(expected["n"])
        bits, answers, flags, times, routed, latencies = [], [], [], [], [], []
        calls = hits = count = used = 0
        assert len(data) == (n+63)//64
        for j, r in enumerate(data):
            assert j == int(r["batch"])
            size = int(r["n"])
            assert size == min(64, n-count)
            buy = list(map(int, r["actions"]))
            ok = list(map(int, r["success"]))
            assert set(buy+ok) <= {0, 1}
            assert len(buy) == len(ok) == size
            assert sum(buy) == int(r["calls"]) and sum(ok) == int(r["hits"])
            aa = raw[count:count+size]
            assert ok == [int(x["paid" if b else "cheap"]) for b, x in zip(buy, aa)]
            count += size
            calls += sum(buy)
            hits += sum(ok)
            used += int(r["swaps"])
            if mode in {"same", "pool", "samefree", "poolfree"}:
                base = [int(int(x["gap"]) <= 52698) for x in aa]
                assert sum(base) == sum(buy)
                assert sum(a != b for a, b in zip(base, buy)) == int(r["swaps"]) * 2
                if mode in {"same", "pool"}:
                    assert used <= count // 40
            else:
                assert used == 0
            ns = list(map(int, r["completion_ns"].split()))
            assert len(ns) == size and sorted(ns) == ns
            assert ns[-1] == int(r["batch_ns"])
            assert 0 < int(r["route_ns"]) < ns[0]
            assert 0 < int(r["cheap_ns"]) <= ns[0] - int(r["route_ns"])
            times.append(ns[-1])
            routed.append(int(r["route_ns"]))
            latencies.extend(ns)
            bits.extend(buy)
            answers.append(r["answers_sha"])
            flags.extend(ok)
            if engine == "direct" and rep == 0:
                curve.append([task, mode, j, count, calls, hits, count-hits, used,
                              (100 * hits - 2 * calls) / 100])
        digest = hashlib.sha256(bytes(bits)).hexdigest()
        assert digest == expected["sha"]
        assert (count, calls, hits, count - hits) == tuple(
            int(expected[k]) for k in ("n", "buys", "hit", "failed"))
        net = (100 * hits - 2 * calls) / 100
        assert net == float(expected["net"])
        identity = (answers, bits, flags)
        assert shared.setdefault((task, mode), identity) == identity
        kind = "preallocated" if mode in OFFLINE else "batch"
        results.append([*key, kind, count, calls, hits, count-hits, net, len(times),
                        *quantiles(times), *quantiles(latencies), sum(times), sum(routed),
                        digest, hashlib.sha256(b"".join(bytes.fromhex(v) for v in answers)).hexdigest()])
        if engine == "direct" and rep == 0:
            for cents in range(11):
                price.append([task, mode, cents / 100, calls, hits,
                              (hits*100 - cents*calls) / 100])
    contrast = []
    for tag in TASKS:
        _, act, good = shared[tag, "same"]
        for baseline in ("gap", "pool"):
            _, control, old = shared[tag, baseline]
            changes = [int(i != j) for i, j in zip(act, control)]
            altered = sum(k * int(r["changed"]) for r, k in zip(lookup[tag], changes))
            gain = sum(i > j for i, j in zip(good, old))
            loss = sum(i < j for i, j in zip(good, old))
            assert sum(changes) == int(ref[tag, baseline]["changed_vs_same"])
            assert gain - loss == int(ref[tag, baseline]["same_minus_method"])
            assert gain + loss <= altered <= sum(changes)
            contrast.append([tag, baseline, sum(changes), altered, gain, loss, gain-loss])
    export("changes.csv", "task baseline changed_calls changed_answers gained lost hit_delta", contrast)
    export("timing.csv", "task mode engine rep scope n calls hits failures net batches "
           "batch_p50_ns batch_p95_ns batch_p99_ns batch_max_ns "
           "completion_p50_ns completion_p95_ns completion_p99_ns completion_max_ns "
           "elapsed_ns route_ns decisions_sha ordered_batch_digests_sha", results)
    export("prefix.csv", "task mode batch seen calls hits failures swaps net", curve)
    export("price.csv", "task mode unit_cost calls hits net", price)
    print(len(ref), "score rows,", len(results), "runs,", sum(map(len, values.values())),
          "batches,", sum(x[5] for x in results), "queries,", sum(x[6] for x in results),
          "conditional reranks")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Checks require Python without -O")
    verify()
