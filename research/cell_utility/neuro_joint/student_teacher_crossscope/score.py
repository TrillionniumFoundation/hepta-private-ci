"""Score the already committed decisions against full archived reconstruction."""
from collections import defaultdict
from itertools import permutations
import json
from pathlib import Path
from struct import unpack
import sys
import numpy as np
from .actions import ROOT, NAMES, prior, check, digest

RANGE = tuple(permutations(range(3)))
M = len(NAMES)
STATES = ("off", "on", "wait", "wait_true", "wrong")


def cold(accepted, demand):
    lookup = np.zeros(145, dtype=np.uint8)
    for page in accepted:
        for vote in page:
            for k in vote[:6]:
                lookup[k] = max(lookup[k], vote[-1]+1)
    final = np.zeros(len(demand), dtype=np.uint8)
    for query in demand.T:
        final = np.where(lookup[query], lookup[query], final)
    return final == 1


def expand(output):
    blocks = np.frombuffer(output, dtype=np.uint8).reshape(-1, 5)
    return ((blocks[:, :, None] >> np.array([0, 2, 4, 6], dtype=np.uint8)) & 3).reshape(-1, M)


def summarize(group, answer, gold, weights):
    check(np.max(answer) <= 2)
    # Use the second order to reweight by actual frequency.
    for ix, w in enumerate((np.ones(len(answer), dtype=np.int64), weights)):
        group[ix, 0] += w @ (answer == 0)
        group[ix, 1] += w @ (answer == 1)
        group[ix, 2] += w @ (answer == 2)
        group[ix, 3] += (w*gold) @ (answer == 2)
        group[ix, 4] += w @ ((answer != 2) & (answer != gold[:, None]))


def main(packet, decisions):
    clock = prior.now()
    ref = json.loads((ROOT/"actions.json").read_bytes())
    check(ref["packet"] == digest(packet) and ref["predictions"] == digest(decisions))
    for name, stamp in ref["programs"].items():
        check(digest(ROOT/name) == stamp)
    check(ref["tags"] == NAMES)
    data = defaultdict(lambda: np.zeros((2, 5, M), dtype=np.int64))
    generation = 0
    with packet.open("rb") as stream, decisions.open("rb") as output:
        check(stream.read(4) == b"HED1")
        for panel in json.loads(prior.INPUT.read_bytes())["records"]:
            n, u, m = unpack("<IIH", stream.read(10))
            check(m == 468 and u == panel["states"])
            order = np.frombuffer(stream.read(4*n), dtype="<u2").reshape(2, n)
            weights = np.bincount(order[1], minlength=u)
            for _ in range(m):
                width = stream.read(1)[0]
                rows = np.frombuffer(stream.read(168), dtype=np.uint8).reshape(6, 4, 7)
                demand = np.frombuffer(stream.read(6*u), dtype=np.uint8).reshape(u, 6)
                check(demand.max() <= width)
                history = np.frombuffer(stream.read(u), dtype=np.uint8)
                route = RANGE[generation%6]
                half = generation//6%2
                for step, source in ((3, route[1]), (5, route[0])):
                    key = f'{step}/{panel["mode"]}/{"ART"[source]}'
                    accepted = rows[1-half::2] if step == 3 else rows
                    actual = cold(accepted, demand)
                    if step == 5:
                        check(np.array_equal(actual, history >> 7))
                    answer = expand(output.read(5*u))
                    check(np.array_equal(answer[:, 0], answer[:, 1]))
                    # Source support identifies an entire missing source.
                    # If only one slot is missing, slot count recovers it.
                    check(np.array_equal(answer[:, 6 if step == 3 else 4], answer[:, 7]))
                    summarize(data[key], answer, actual, weights)
                generation += 1
        check(not stream.read(1) and not output.read(1) and generation == 2808)
    base = json.loads((prior.ROOT/"results.json").read_bytes())["archive"]["overall"]
    summary = {}
    for key in ("3", "5", "all"):
        record = sum(v for k, v in data.items() if key == "all" or k.startswith(key+"/"))
        for j, kind in enumerate(("unique", "frequency")):
            old = base[key][kind]
            check(np.all(record[j, 4] == 0) and np.all(record[j, :3].sum(axis=0) == old["total"]))
            check(np.all(record[j, 1]+record[j, 3] == old["yes"]))
            check(record[j, 2, 0] == old["broad_pending"] and record[j, 2, 7] == old["bound_pending"])
        summary[key] = record.tolist()
    sources = {k: digest(ROOT/k) for k in ("actions.json", "score.py")}
    report = dict(source=sources, tags=NAMES, fields=STATES, weighting=("unique", "frequency"),
                  groups={k: v.tolist() for k, v in data.items()}, summary=summary)
    return report, dict(total=prior.elapsed(clock))


if __name__ == "__main__":
    check(len(sys.argv) == 4)
    prior.store(*main(Path(sys.argv[2]), Path(sys.argv[3])))
