"""Independent verification by grouping the 63 possible supports by observed signatures."""
from functools import lru_cache
from hashlib import sha256
from itertools import permutations
from pathlib import Path
from struct import unpack
import json
import sys
from time import process_time_ns, perf_counter_ns

import numpy as np

HERE = Path(__file__).parent
RAW = HERE.parent/"student_teacher_crossedits"/"input.json"
WIDTHS = [0, 0, 1, 2, 3, 4, 3, 6]
RULES = [*[str(i) for i in range(8)], *("only"+str(i) for i in range(6)),
         *("omit"+str(i) for i in range(6))]
ORDERS = tuple(permutations(range(3)))


def check(ok):
    if not ok:
        raise ValueError("visibility disagreement")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def transforms(v):
    selected = tuple(i for i in range(6) if v >> i & 1)
    subjects = tuple(sorted({j//2 for j in selected}))
    s, t = len(subjects), len(selected)
    return None, None, t == 1, s, t, (s, t), subjects, selected


@lru_cache(maxsize=None)
def independent_cases(visible, missing):
    available = np.zeros((8, 64), dtype=np.uint8)
    exact = np.zeros((8, 64), dtype=np.uint8)
    for arm in range(8):
        signatures = [(x & visible, transforms(x)[arm]) for x in range(64)]
        for truth in range(1, 64):
            group = [v for v in range(int(arm != 0), 64) if signatures[v] == signatures[truth]]
            exact[arm, truth] = len(group) == 1
            available[arm, truth] = any(k & missing for k in group)
    return exact, available


def flags(layer):
    types = np.zeros((20, len(layer)), dtype=np.uint8)
    types[:8] = np.arange(8)[:, None]
    types[8:14] = np.where(layer == np.arange(6)[:, None], 7, 1)
    types[14:] = np.where(layer == np.arange(6)[:, None], 1, 7)
    return types


def check_support(board, source_ids, requests, frequencies, live, pending, target, shared, stats, tallies):
    exact, possible = independent_cases(live, pending)
    accurate = exact[board, source_ids]
    possible = possible[board, source_ids]
    code = np.zeros(len(source_ids), dtype=np.uint8)
    actual = np.zeros_like(code)
    selected = [s for s in range(6) if live & (1<<s)]
    for j in range(6):
        if j in selected or j in target:
            slot = shared[j]
            for row in slot:
                value = int(row[6])+1
                for index in row[:6]:
                    actual[index] = max(actual[index], value)
                    if j in selected:
                        code[index] = max(code[index], value)
    stats[:, 0] += len(source_ids)-1
    stats[:, 1] += accurate[:, 1:].sum(axis=1, dtype=np.int64)
    stats[:, 2] += int(np.count_nonzero(code))
    stats[:, 3] += possible[:, 1:].sum(axis=1, dtype=np.int64)
    table = np.where(code==2, 1, np.where(possible, 3, code*2))
    table[:, 0] = 0
    freq = np.zeros((20, len(requests)), dtype=np.uint8)
    result = np.zeros(len(requests), dtype=np.uint8)
    for col in requests.T:
        update = table[:, col]
        freq = np.where(update, update, freq)
        result = np.where(actual[col], actual[col], result)
    packed = np.maximum(freq, 1)-1
    yes = result == 1
    check(np.all((packed == 2) | (packed == yes)))
    for j, measure in enumerate((np.ones_like(frequencies), frequencies)):
        for n in range(3):
            tallies[j, n] += (packed == n) @ measure
        tallies[j, 3] += (packed == 2) @ (measure*yes)
    return np.sum(
        packed.T.reshape(-1, 5, 4)*np.array([1, 4, 16, 64], dtype=np.uint8), axis=2,
        dtype=np.uint8).tobytes()

def main(path):
    actions = json.loads((HERE/"actions.json").read_bytes())
    result = json.loads((HERE/"results.json").read_bytes())
    facts = json.loads((HERE/"absence.json").read_bytes())["summary"]
    for record in (result["source"], actions["programs"]):
        for k, d in record.items():
            check(digest(HERE/k) == d)
    check(digest(path) == actions["packet"])
    stats = [np.zeros((20, 4), dtype=np.int64) for _ in range(2)]
    sizes = np.zeros(20, dtype=np.int64)
    totals = {}
    stamp = sha256()
    index = 0
    count = 0
    with path.open("rb") as stream:
        check(stream.read(4) == b"HED1")
        for panel in json.loads(RAW.read_bytes())["records"]:
            n, u, m = unpack("<IIH", stream.read(10))
            check(n == panel["opportunities"] and u == panel["states"] and m == 468)
            hist = np.bincount(np.frombuffer(stream.read(4*n), dtype="<u2")[:n], minlength=u)
            for _ in range(m):
                size = stream.read(1)[0]
                shared = np.frombuffer(stream.read(168), dtype=np.uint8).reshape(6, 4, 7)
                queries = np.frombuffer(stream.read(6*u), dtype=np.uint8).reshape(u, 6)
                stream.read(u)
                membership = np.zeros(size+1, dtype=np.uint8)
                layers = np.full(size+1, -1, dtype=np.int16)
                for j in range(6):
                    for row in shared[j]:
                        for k, label in enumerate(row[:6]):
                            check(layers[label] in (-1, k))
                            layers[label] = k
                            membership[label] |= 1<<j
                check(np.min(membership[1:]) > 0)
                count += sum(6-int(k).bit_count() for k in membership[1:])
                choices = flags(layers)
                sizes += (np.asarray(WIDTHS)[choices[:, 1:]].sum(axis=1)+7)//8
                route, half = ORDERS[index%6], (index//6)%2
                for j, step in enumerate((3, 5)):
                    s = route[1-j]
                    pending = (3 if not j else 1<<half) << (2*s)
                    live = (42 if half==0 else 21) & ~pending if not j else 63 ^ pending
                    actual_slots = [2*s+(half if j else 1-half)]
                    key = str(step)+"/"+panel["mode"]+"/"+"ART"[s]
                    if key not in totals:
                        totals[key] = np.zeros((2, 5, 20), dtype=np.int64)
                    stamp.update(check_support(choices, membership, queries, hist, live, pending,
                                               actual_slots, shared, stats[j], totals[key]))
                index += 1
        check(not stream.read(1) and index == 2808 and count == facts["all"])
    check(stamp.hexdigest() == actions["predictions"])
    check(sizes.tolist() == actions["result"]["bytes"])
    for j, key in enumerate(("three", "five")):
        check(stats[j].tolist() == actions["result"][key]["scope"])
    check({k: v.tolist() for k, v in totals.items()} == result["groups"])
    for key in ("3", "5", "all"):
        pooled = sum(v for k, v in totals.items() if key == "all" or k[0] == key)
        check(pooled.tolist() == result["summary"][key])
    return dict(verified_sets=len(totals), profiles=len(RULES), early=stamp.hexdigest(),
                deployment_keys=int(stats[0][0, 0]), universal_absences=count,
                sources={k: digest(HERE/k) for k in ("actions.json", "results.json", "absence.json", "audit.py")})


if __name__ == "__main__":
    check(len(sys.argv) == 3)
    start = process_time_ns(), perf_counter_ns()
    summary = main(Path(sys.argv[2]))
    delta = process_time_ns()-start[0], perf_counter_ns()-start[1]
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(dict(total=delta)), file=stream)
    print(json.dumps(summary, indent=2, sort_keys=True))
