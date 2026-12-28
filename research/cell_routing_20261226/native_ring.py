"""Frozen 32-seed learning test. Inference reads only new state and a starting token."""
from collections import Counter
from hashlib import sha256
import json
from statistics import median
from struct import pack
import sys
from time import perf_counter_ns

from native_entry import WordMachine, IMAGE
from native_reference import host, ring, WordFrame
from native_checks import check


def run(machine=None):
    results = {}
    states = sha256()
    elapsed = {"native": [], "reference": []}
    calls = 0

    def compare(f, timed=False):
        nonlocal calls
        engines = [("reference", host)]
        if machine:
            engines += [("native", machine)]
        if calls % 2 == 0:
            engines.reverse()
        calls += 1
        records = {}
        for tag, engine in engines:
            begin = perf_counter_ns()
            frame = engine(f)
            ns = perf_counter_ns() - begin
            if timed:
                elapsed[tag].append(ns)
            check(frame[0] == 0, "failed episode")
            records[tag] = frame[1]
        check(len(set(records.values())) == 1, ("divergence", calls))
        data = records["reference"]
        states.update(data)
        return f.parse(data)

    for mode in ("empty", "omit_last", "full"):
        counts = Counter()
        rows = []
        for seed in range(32):
            order, edges, start = ring(seed)
            lessons = {"empty": (), "omit_last": edges[:-1], "full": edges}[mode] * 128
            f = WordFrame(8,8,start,lessons,24,order[0])
            weights, combined = compare(f, mode=="full")
            counts["changed_embedding"] += int(weights[:64] != start[:64])
            counts["changed_readout"] += int(weights[64:] != start[64:])
            codes = []
            for i,x in enumerate(order):
                expected = tuple(order[(i+j+1)%8] for j in range(24))
                # No training records left in this call, including the priming edge.
                out, tokens = compare(WordFrame(8,8,weights,(),24,x))
                check(pack("<128d", *out) == pack("<128d", *weights), "inference mutated state")
                if i == 0:
                    check(tokens == combined, "combined versus isolated")
                counts["rollouts"] += 1
                counts["exact"] += int(tokens == expected)
                counts["tokens"] += sum(a==b for a,b in zip(tokens, expected, strict=True))
                key = "last_correct" if i == 7 else "other_correct"
                counts[key] += int(tokens[0] == expected[0])
                codes.append(tokens[0])
            counts["all_seeds_correct"] += int(codes == order[1:]+order[:1])
            rows.append("".join(map(str,codes)))
        results[mode] = dict(counts=dict(counts), first_outputs=rows)
    timing = {k: dict(n=len(a), min=min(a), median=median(a), max=max(a), total=sum(a))
              for k,a in elapsed.items() if a}
    return dict(image=IMAGE if machine else None, episodes=calls, outcomes=results,
                measured_training_and_rollout_ns=timing, state_stream=states.hexdigest())


if __name__ == "__main__":
    print(json.dumps(run(WordMachine(sys.argv[1]) if len(sys.argv)>1 else None), sort_keys=True))
