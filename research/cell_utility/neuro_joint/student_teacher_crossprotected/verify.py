"""Independent replay via the two extreme records, plus fixed-cardinality identities."""
from collections import Counter
from hashlib import sha256
from itertools import permutations
from math import comb
from pathlib import Path
import json
from struct import unpack
import sys
from time import process_time_ns, perf_counter_ns
import numpy as np

HERE = Path(__file__).parent
OLD = HERE.parent/"student_teacher_crosscert"/"actions.json"
INFO = HERE.parent/"student_teacher_crossedits"/"input.json"


def verify(ok):
    if not ok:
        raise ArithmeticError("protected check failed")


def stamp(path):
    return sha256(path.read_bytes()).hexdigest()


def bounds(values, ids):
    return [[int(min(values[i][k] for i in ids)), int(max(values[i][k] for i in ids))]
            for k in range(len(values[0]))]


def aggregate(by_step, costs):
    fields = ("silent", "alert", "wait", "freq_silent", "freq_alert", "freq_wait",
              "key_occurrences", "full", "incremental_full")
    result = []
    for count in range(7):
        indices = [i for i in range(64) if i.bit_count() == count]
        verify(len(indices) == comb(6, count))
        price = set(costs[i] for i in indices)
        verify(len(price) == 1)
        record = dict(size=count, grants=len(indices), bytes=int(price.pop()))
        for stage, data in by_step.items():
            full = data[:, 7, None]
            table = np.column_stack([data, full-full[-1]])
            diff = table[indices, :6]-table[-1, :6]
            retained = comb(6-(2 if stage == 3 else 1), count)
            verify((diff.sum(axis=0) == retained*(table[0, :6]-table[-1, :6])).all())
            record["step"+str(stage)] = dict(zip(fields, bounds(table, indices), strict=True))
        joint = by_step[3]+by_step[5]
        extra = joint[:, 7]-joint[-1, 7]
        record["both"] = dict(zip(fields, bounds(np.column_stack([joint, extra]), indices), strict=True))
        result.append(record)
    return result


def check(packet, prior):
    record = json.loads(OLD.read_bytes())
    data = json.loads((HERE/"actions.json").read_bytes())
    verify(stamp(packet) == record["packet"] == data["packet"])
    verify(stamp(prior) == record["early"])
    for filename, value in data["files"].items():
        verify(stamp(HERE/filename) == value)
    label = sha256()
    body = sha256()
    sampled = {}
    charges = [0]*64
    order = list(permutations(range(3)))
    psets = [frozenset(i for i in range(6) if mask >> i & 1) for mask in range(64)]
    hidden = Counter()
    serial = 0
    with packet.open("rb") as stream, prior.open("rb") as approved:
        verify(stream.read(4) == b"HED1")
        for panel in json.loads(INFO.read_bytes())["records"]:
            n, r, size = unpack("<IIH", stream.read(10))
            verify((n, r, size) == (panel["opportunities"], panel["states"], 468))
            freq = np.bincount(np.frombuffer(stream.read(2*n), dtype="<u2"), minlength=r)
            stream.seek(2*n, 1)
            for _ in range(size):
                width = stream.read(1)[0]
                rows = stream.read(168)
                stream.seek(7*r, 1)
                slots = [set(x for pos, x in enumerate(rows[28*j:28*j+28]) if pos%7<6)
                         for j in range(6)]
                verify(set.union(*slots) == set(range(1, width+1)))
                single = [len(s-set().union(*(slots[:i]+slots[i+1:]))) for i, s in enumerate(slots)]
                bits = [bytes(int(key in slots[j]) for j in range(6)) for key in range(1, width+1)]
                # Rebuild packed bytes using string indexing, without numpy packing.
                local = sha256()
                for p in sorted(range(64), key=int.bit_count):
                    if p == 63:
                        continue
                    seq = bytes(i for i in range(6) if i not in psets[p])
                    value = 0
                    for item in reversed(bits):
                        for j in reversed(seq):
                            value = (value<<1) | item[j]
                    size_bytes = (len(seq)*width+7)//8
                    charges[p] += size_bytes
                    local.update(value.to_bytes(size_bytes, "little"))
                body.update(local.digest())
                a, b, _ = order[serial%6]
                d = (serial//6)%2
                serial += 1
                for stage, actor, gap in [(3, b, {2*b, 2*b+1}), (5, a, {2*a+d})]:
                    visible = ({j for j in range(6) if j//2 != b and j%2 != d}
                               if stage == 3 else set(range(6))-gap)
                    # Read only the old frozen two reference outputs for comparison.
                    old = np.frombuffer(approved.read(3*r), dtype=np.uint8).reshape(r, 3)
                    both = [np.concatenate([np.bincount(old[:, k], minlength=3),
                             np.bincount(old[:, k], weights=freq, minlength=3)]).astype(np.int64)
                            for k in (1, 2)]
                    selector = np.array([int(not gap.intersection(p)) for p in psets])
                    label.update(np.ascontiguousarray(old[:, selector+1].T))
                    block = sampled.setdefault(f"{panel['mode']}-{stage}-{'ART'[actor]}",
                                               np.zeros((64, 8), dtype=np.int64))
                    block[:, :6] += np.stack(both)[selector]
                    block[:, 6] += width
                    for p, collection in enumerate(psets):
                        remaining = collection-visible
                        count = len(remaining)
                        block[p, 7] += (width if not count else
                                        single[next(iter(remaining))] if count == 1 else 0)
                    hidden[tuple(sorted(gap))] += 1
        verify(serial == 2808 and not approved.read(1) and not stream.read(1))
    verify(charges == data["bytes"] and label.hexdigest() == data["decisions"])
    verify(body.hexdigest() == data["payload"])
    verify({k:v.tolist() for k, v in sampled.items()} == data["groups"])
    by_step = {stage:sum(v for k, v in sampled.items() if int(k.split("-")[1]) == stage)
               for stage in (3, 5)}
    verify((by_step[3]+by_step[5]).tolist() == data["totals"])
    return dict(files={f:stamp(HERE/f) for f in ("actions.json", "verify.py")},
                earlier=stamp(OLD), panel=stamp(INFO), requests_per_grant=record["unique"],
                comparisons=64*record["unique"], decisions=label.hexdigest(), payload=body.hexdigest(),
                unresolved=[dict(gap=k, times=v) for k,v in sorted(hidden.items())],
                ranges=aggregate(by_step, charges))


if __name__ == "__main__":
    verify(len(sys.argv) == 4)
    cpu, wall = process_time_ns(), perf_counter_ns()
    report = check(Path(sys.argv[2]), Path(sys.argv[3]))
    elapsed = process_time_ns()-cpu, perf_counter_ns()-wall
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(total=elapsed)), file=out)
    print(json.dumps(report, sort_keys=True, indent=2))
