"""Apply precisely the same spending limit to all five original soft readouts."""
import argparse
import csv
import json
import random

from fuse import source
from game import EXTRA, HERE, INPUT, PANELS, check_reference, data, read, reference, replay
from run import csv_text, table


def causality():
    rng = random.Random(53723)
    def all_choices(windows):
        output = {}
        for mode in range(8):
            output.update(replay(windows, mode))
        for special in EXTRA:
            output.update(replay(windows, 7, special))
        return output
    windows = [[4, rng.randbytes(10).hex(), bytes([1,0,1,0,0]).hex(), 3] for _ in range(6)]
    expected = all_choices(windows)
    count = 0
    for j in range(6):
        for t in range(4, 10):
            altered = [w.copy() for w in windows]
            b = bytearray.fromhex(altered[j][1])
            b[t] ^= 128
            b[t+1:] = rng.randbytes(9-t)
            altered[j][1] = b.hex()
            for future in altered[j+1:]:
                future[1] = rng.randbytes(10).hex()
            actual = all_choices(altered)
            for name, paths in expected.items():
                assert actual[name][:j] == paths[:j]
                assert actual[name][j][:t-3] == paths[j][:t-3]
                count += 1
    return count


def replay_soft(key):
    online = reference()
    soft = source(INPUT / "credit.py", "6f79e039f67af1d5227301d1a0a386da90ccbde2983bc822cf11d6f538360de4")
    reference_vote = soft.vote
    def capture(bits, weights, tie):
        result = reference_vote(bits, weights, tie)
        if len(bits) == 12:
            outputs.append(result)
        return result
    soft.vote = capture
    series = []
    with (INPUT / (key + ".credit.csv")).open() as f:
        rows = iter(list(csv.DictReader(f)))
    for group, name, windows in data(key):
        choices, gate = check_reference(online, windows)
        truth = [bytes(x >> 7 for x in bytes.fromhex(h)[n:]) for n, h, _, _ in windows]
        outputs = []
        generator = soft.rollout(windows)
        for k in soft.NAMES:
            choices[k] = []
            choices[k+"_guard"] = []
        for index, item in enumerate(generator):
            row = next(rows)
            assert group == row["cluster"] and name == row["series"]
            assert item == [int(x) for x in list(row.values())[2:]]
            assert len(outputs) == len(soft.NAMES) * len(truth[index])
            for i, k in enumerate(soft.NAMES):
                raw = bytes(outputs[i::len(soft.NAMES)])
                assert sum(a == y for a,y in zip(raw,truth[index])) == int(row[k])
                b = 1
                guarded = bytearray()
                for proposal, fallback, y in zip(raw, gate[index], truth[index], strict=True):
                    choice = proposal if b else fallback
                    guarded.append(choice)
                    b += (choice == y) - (fallback == y)
                    assert b >= 0
                choices[k].append(raw)
                choices[k+"_guard"].append(bytes(guarded))
            outputs.clear()
        choices["gate"] = gate
        series.append((group,name,truth,choices))
    assert next(rows,None) is None
    return series


def summarize(name, series):
    from collections import defaultdict
    from statistics import fmean
    output = []
    keys = [127, 111, "gate", "reset", "meta", "pooled", "last", "per_window"]
    for key in keys:
        for k in ([key, key+"_guard"] if isinstance(key, str) and key != "gate" else [key]):
            groups = defaultdict(list)
            correct = better = worse = unsafe = 0
            for group, _, y, a in series:
                rates = []
                for truth, votes, gate, equal in zip(y, a[k], a["gate"], a[111], strict=True):
                    bal = 1
                    low = 1
                    hits = 0
                    for target, x, b, r in zip(truth, votes, gate, equal, strict=True):
                        hits += x == target
                        better += x == target and x != r
                        worse += x != target and x != r
                        bal += (x == target) - (b == target)
                        low = min(bal,low)
                    unsafe += low < 0
                    rates.append(hits/len(truth))
                    correct += hits
                groups[group].append(fmean(rates))
            pct = 100 * fmean(fmean(v) for v in groups.values())
            output.append(dict(panel=name, strategy=k, macro_pct="%.9f" % pct,
                               hits=correct, gain_vs_equal_guard=better,
                               loss_vs_equal_guard=worse, unsafe_windows=unsafe))
    for r in output:
        assert r["hits"] - output[1]["hits"] == r["gain_vs_equal_guard"] - r["loss_vs_equal_guard"]
    return output


def main():
    if not __debug__:
        raise SystemExit("Keep assertions enabled")
    ap = argparse.ArgumentParser()
    ap.add_argument("--generate", action="store_true")
    args = ap.parse_args()
    print("future perturbations", causality(), flush=True)
    rows = []
    for key in PANELS:
        series = replay_soft(key)
        rows.extend(summarize(key,series))
        if key == "hour193":
            membership = json.loads(read("clusters.json",
                "beef62bbda14d7afcaa22aa289e725874e2bf0ef6841f7f4866d188a5cb8c759"))
            ids = membership["membership"]["prefix180_0.9"]
            filtered = [(i, n, y, a) for i, (_, n, y, a) in zip(ids, series, strict=True) if i >= 122]
            assert len(filtered)==107 and len({p[0] for p in filtered})==105
            rows.extend(summarize("hour193_filtered",filtered))
        print(key,flush=True)
    table(HERE / "controls.csv", csv_text(rows), args.generate)


if __name__ == "__main__":
    main()
