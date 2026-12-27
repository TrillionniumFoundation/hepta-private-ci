"""Independent reconstruction using row sets, queue order and bitset arithmetic."""
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
import json
from hashlib import sha256
import sys
from struct import unpack
import numpy as np

from ..student_teacher_crossedits.pack import fit, h, encoded

HERE = Path(__file__).parent
OLD = HERE.parent/"student_teacher_crossedits"
N = 468
ARMS = ("exact", "stale", "drop", "wait", "agree", "union", "mixed",
        "shared1", "shared2", "shared4", "shared8")


def check(ok):
    if not ok:
        raise ValueError("certificate mismatch")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def table(rows):
    entry = np.zeros(145, dtype=np.uint8)
    for _, key, y in rows:
        entry[key] |= 1 << y
    entry[entry == 3] = 2
    return entry


def predict(codes, demand):
    selected = np.zeros(len(demand), dtype=np.uint8)
    for column in demand.T[::-1]:
        selected = np.where(selected != 0, selected, codes[column])
    return selected == 1


def validate(cells, queries, expected, tally):
    records = [set() for _ in range(3)]
    result = np.zeros((3, len(queries)), dtype=np.uint16)
    for s in range(3):
        for i, row in enumerate(cells[s]):
            records[s].update((i, int(k), int(row[-1])) for k in row[:-1])
    full = table(set.union(*records))
    before = (expected >> 7) & 1
    check(np.array_equal(before, predict(full, queries)))
    for s in range(3):
        known = records[(s+1)%3] | records[(s+2)%3]
        off = table(known)
        frozen = (expected >> (7 ^ (1 << s))) & 1
        check(np.array_equal(frozen, predict(off, queries)))
        result[s] |= before+2*frozen
        versions = []
        for b in range(2):
            kept = {x for x in records[s] if x[0]//4 != b}
            ideal = table(known | kept)
            versions.append(ideal)
            tally["before_"+str(b)][s] += int(np.count_nonzero(full != ideal))
            tally["whole_"+str(b)][s] += int(np.count_nonzero(off != ideal))
            result[s] |= predict(ideal, queries).astype(np.uint16) << (2+b)
            for fidx, f in enumerate((1, 2, 4, 8)):
                lost = {(i%f, k) for i, k, _ in records[s] - kept}
                survivors = {x for x in kept if (x[0]%f, x[1]) not in lost}
                imprecise = table(known | survivors)
                tally[f"shared{f}_{b}"][s] += int(np.count_nonzero(imprecise != ideal))
                result[s] |= predict(imprecise, queries).astype(np.uint16) << (4+2*fidx+b)
        k = int(np.count_nonzero(versions[0] != versions[1]))
        a = int(np.count_nonzero(((result[s] >> 2) ^ (result[s] >> 3)) & 1))
        tally["conflict"][s] += k
        tally["conflict_queries"][s] += a
        tally["models_key_conflict"][s] += int(k>0)
        tally["models_query_conflict"][s] += int(a>0)
    return result


def replay(data, keys, mode, queue):
    # Unlike the original scorer, visit task, trial, teacher order and consume the
    # exact original queue. Each archived return precedes the paired target event.
    position = iter(queue)
    teachers = fit.task.src.TEACHERS
    samples = {name: {} for name in teachers}
    for key in sorted(keys):
        order = sorted(data[teachers[0]][key])
        for name in teachers:
            check(sorted(data[name][key]) == order and len(order) == 4)
            samples[name][key] = []
        for trial in order:
            for name in teachers:
                session = data[name][key][trial]
                count = Counter()
                visible = fit.task.adapt(session, mode == "service_lookup", count)
                result = fit.task.src.stream(visible, "lookup", lambda *_: int(next(position)), count)
                samples[name][key].extend(result)
    check(next(position, None) is None)
    return samples


def bits(tags):
    dense = {}
    for i in range(12):
        matrix = np.packbits(((tags >> i)&1).T, axis=1)
        dense[i] = [int.from_bytes(j, "big") for j in matrix]
    return dense


def entries(bits_, events, half):
    rows = {k: [0]*10 for k in ARMS}
    for idx, label in events:
        mask = [bits_[i][idx] for i in range(12)]
        good = mask[2+half]
        uncertain = mask[2]^mask[3]
        readings = dict(exact=good, stale=mask[0], drop=mask[1], wait=0,
                        agree=mask[2]&mask[3], union=mask[2]|mask[3])
        for i, f in enumerate((1, 2, 4, 8)):
            readings["shared"+str(f)] = mask[4+2*i+half]
        for key, block in readings.items():
            more = (block & ~good).bit_count()
            less = (good & ~block).bit_count()
            row = rows[key]
            row[9] += (block^good).bit_count()
            row[8] += (4 if label >= 2 else -1)*block.bit_count()
            if key == "wait":
                row[7] += N
            if key == "agree":
                row[7] += uncertain.bit_count()
            if label < 2:
                row[5] += more
                row[2] += less
            else:
                row[label-2] += more
                row[label+1] += less
    for row in rows.values():
        row[6] = row[8]-rows["exact"][8]
    # Four of five shares in the union and one in the agreement rule,
    # but no waiting in the randomized rule.
    mixed = [a+4*b for a, b in zip(rows["agree"], rows["union"], strict=True)]
    mixed[7] = 0
    scaled = {k: [5*x for x in row] for k, row in rows.items()}
    scaled["mixed"] = mixed
    return scaled

def summary(collection, trace):
    metrics = {}
    for i, name in enumerate(("first", "second", "balanced")):
        rows = {}
        for arm in ARMS:
            gain = []
            total = [F(0)]*10
            for key in sorted(collection):
                n, x, y = collection[key]
                a, b = x[arm], y[arm]
                c = a if i == 0 else b if i == 1 else [j+k for j, k in zip(a, b, strict=True)]
                denom = 5*n*N*(2 if i == 2 else 1)
                trace.update(encoded([n, denom, c]))
                gain.append(F(c[6], denom))
                for j, k in enumerate(c):
                    total[j] += F(k, denom)
            total = [round(float(x/len(gain)), 10) for x in total]
            rows[arm] = total+[sum(x > 0 for x in gain), gain.count(0),
                               sum(x < 0 for x in gain), round(float(min(gain)), 10)]
        metrics[name] = rows
    return dict(n=len(collection), metrics=metrics)


def bound():
    # At a conflict, false alarm with probability p in one admissible world,
    # missed action with probability 1-p in another, with prices one and four.
    p = F(4, 5)
    check(p == 4*(1-p))
    for n in range(1, 101):
        for k in range(n+1):
            x = F(k, n)
            check(max(x, 4*(1-x)) >= p and (x+(1-x))/2 == F(1, 2))
    return dict(missed_price=4, false_price=1, worst_given_conflict=str(p),
                deterministic_worst=1, balanced_disagreement="1/2")


def main(repo, packet):
    start = h.now()
    model = json.loads((HERE/"actions.json").read_bytes())
    ledger = json.loads((HERE/"results.json").read_bytes())
    for group in (model, ledger):
        for name, d in group["sources"].items():
            check(digest(HERE/name) == d)
    check(digest(packet) == model["packet"])
    _, _, split = fit.split.run(repo)
    meta = json.loads((OLD/"input.json").read_bytes())["records"]
    data = {t: fit.task.src.read(repo, t)[0] for t in fit.task.src.TEACHERS}
    recorded = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
    timings = dict(read=h.elapsed(start))
    actions = sha256()
    with packet.open("rb") as stream:
        check(stream.read(4) == b"HED1")
        for item, counts in zip(meta, model["records"], strict=True):
            scope, mode = item["scope"], item["mode"]
            t = h.now()
            n, u, m = unpack("<IIH", stream.read(10))
            check((n, u, m) == (item["opportunities"], item["states"], N))
            queue = np.frombuffer(stream.read(n*4), dtype="<u2")[:n]
            labels = replay(data, split[scope][1], mode, queue)
            tally = defaultdict(lambda: [0, 0, 0])
            tags = np.empty((N, 3, u), dtype="<u2")
            for j in range(N):
                width = stream.read(1)[0]
                row = np.frombuffer(stream.read(168), dtype=np.uint8).reshape(3, 8, 7)
                demand = np.frombuffer(stream.read(u*6), dtype=np.uint8).reshape(u, 6)
                check(int(demand.max()) <= width)
                expected = np.frombuffer(stream.read(u), dtype=np.uint8)
                tags[j] = validate(row, demand, expected, tally)
            check(tally == counts)
            actions.update(tags.tobytes())
            for idx, src in enumerate("ART"):
                b = bits(tags[:, idx, :])
                for name, cases in labels.items():
                    records = {}
                    for task, events in cases.items():
                        x, y = entries(b, events, 0), entries(b, events, 1)
                        conflicts = x["agree"][7]
                        for arm in ("agree", "union", "mixed"):
                            check(x[arm][9]+y[arm][9] == conflicts)
                        for arm in ("drop", "stale", "wait"):
                            check(x[arm][9]+y[arm][9] >= conflicts)
                        records[task] = (len(events), x, y)
                    recorded[mode][name][src][scope] = records
            timings[scope+"_"+mode] = h.elapsed(t)
        check(not stream.read(1) and actions.hexdigest() == model["decision"])
    trace = sha256()
    accepted = {}
    rows = 0
    for mode in fit.MODES:
        passed = {s: {a: True for a in ARMS} for s in "ART"}
        for name in fit.task.src.TEACHERS:
            for s in "ART":
                reports = recorded[mode][name][s]
                reports["all"] = {k: v for group in reports.values() for k, v in group.items()}
                check(len(reports["all"]) == 114)
                for fold, items in reports.items():
                    trace.update(encoded([mode, name, s, fold]))
                    current = summary(items, trace)
                    check(current == ledger["studies"][mode][name][s][fold])
                    rows += len(ARMS)*3
                    if fold != "all":
                        for arm in ARMS:
                            for where in ("first", "second"):
                                metrics = current["metrics"][where][arm]
                                if metrics[10] == 0 or metrics[12]:
                                    passed[s][arm] = False
        accepted[mode] = passed
    check(trace.hexdigest() == ledger["per_task"] and accepted == ledger["verdict"])
    return dict(bound=bound(), decisions=actions.hexdigest(), groups=rows, per_task=trace.hexdigest(),
                files={k: digest(HERE/k) for k in ("actions.json", "results.json", "audit.py")}), dict(
                    timings, total=h.elapsed(start))


if __name__ == "__main__":
    check(len(sys.argv) == 4)
    data, timing = main(Path(sys.argv[2]), Path(sys.argv[3]))
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(timing, sort_keys=True, indent=2), file=stream)
    print(json.dumps(data, sort_keys=True, indent=2))
