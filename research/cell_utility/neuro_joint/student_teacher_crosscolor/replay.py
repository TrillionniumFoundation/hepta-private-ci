"""Round-trip the proved per-key codes, keeping all incomplete labels out of prediction."""
from collections import Counter
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys
from struct import unpack
from time import process_time_ns, perf_counter_ns
import numpy as np

from .verify import ROOT, check, digest, consultations

PREVIOUS = ROOT.parent/"student_teacher_crosscert"/"actions.json"
PACKETS = ROOT.parent/"student_teacher_crossedits"/"input.json"
OLD = ROOT.parent/"student_teacher_crossscope"/"actions.json"
ORDERS = tuple(permutations(range(3)))
CHOICES = ("common", "none", "isolated")


def get_encoders():
    palettes = json.loads((ROOT/"palette.json").read_bytes())["results"]
    maps = {}
    for name in CHOICES:
        encoder = {mask: i for i, group in enumerate(palettes[name]["code"]) for mask in group}
        check(set(encoder) == set(range(1, 64)))
        maps[name] = encoder
    return maps


def cases():
    return tuple((sum(1<<x for x in seen), sum(1<<x for x in hidden))
                 for seen, hidden in consultations("common"))


def receivers(encoder):
    outputs = {}
    for seen, hidden in cases():
        table = {}
        for state, symbol in encoder.items():
            key = state & seen, symbol
            decision = bool(state & hidden)
            if key not in table:
                table[key] = [decision, 0]
            check(decision == table[key][0])
            table[key][1] += 1
        outputs[seen, hidden] = table
    return outputs


def compress(codes, radix):
    value = 0
    for code in codes:
        check(0 <= code < radix)
        value = value*radix+int(code)
    size = ((radix**len(codes)-1).bit_length()+7)//8
    return value.to_bytes(size, "little")


def expand(blob, size, radix):
    check(len(blob) == ((radix**size-1).bit_length()+7)//8)
    value = int.from_bytes(blob, "little")
    revived = [0]*size
    for i in range(size-1, -1, -1):
        value, revived[i] = divmod(value, radix)
    check(value == 0)
    return revived


def infer(table, live, absent, confirmed, codes, requests, authorized):
    if not authorized or (live, absent) not in table:
        return np.full(len(requests), 2, dtype=np.uint8), 0
    possible = table[live, absent]
    hit = np.zeros(145, dtype=np.int16)
    veto = np.zeros(145, dtype=bool)
    for slot, items in confirmed.items():
        for row in items:
            hit[row[:6]] |= 1<<slot
            if row[-1]:
                veto[row[:6]] = True
    votes = np.zeros(145, dtype=np.uint8)
    exposed = 0
    for k, symbol in enumerate(codes, 1):
        enabled, count = possible[int(hit[k]), symbol]
        exposed += count == 1
        votes[k] = 1 if veto[k] else 3 if enabled else 2 if hit[k] else 0
    answer = np.zeros(len(requests), dtype=np.uint8)
    for column in requests.T:
        answer = np.where(votes[column], votes[column], answer)
    return np.maximum(answer, 1)-1, exposed


def replay(packet, early):
    frozen = json.loads(PREVIOUS.read_bytes())
    check(digest(early) == frozen["early"] and digest(packet) == frozen["packet"])
    source = json.loads((ROOT/"verify.json").read_bytes())
    for file, stamp in source["files"].items():
        check(digest(ROOT/file) == stamp)
    encoders = get_encoders()
    tables = {name: receivers(encoders[name]) for name in CHOICES}
    exposure = {name: Counter() for name in CHOICES}
    packed = {name: sha256() for name in CHOICES}
    rank = 0
    with packet.open("rb") as stream, early.open("rb") as target:
        check(stream.read(4) == b"HED1")
        for info in json.loads(PACKETS.read_bytes())["records"]:
            n, u, m = unpack("<IIH", stream.read(10))
            check((n, u, m) == (info["opportunities"], info["states"], 468))
            stream.seek(4*n, 1)
            for _ in range(m):
                width = stream.read(1)[0]
                x = np.frombuffer(stream.read(168), dtype=np.uint8).reshape(6, 4, 7)
                req = np.frombuffer(stream.read(u*6), dtype=np.uint8).reshape(u, 6)
                stream.seek(u, 1)
                direction = rank//6%2
                source3, source5 = ORDERS[rank%6][1], ORDERS[rank%6][0]
                rank += 1
                # Enrollment reads keys only. Index 0 remains unknown.
                sets = np.zeros(145, dtype=np.uint8)
                for slot in range(6):
                    sets[x[slot, :, :6]] |= 1<<slot
                revived = {}
                for kind, mapping in encoders.items():
                    radix = source["results"][kind]["letters"]
                    ids = [mapping[int(index)] for index in sets[1:width+1]]
                    blob = compress(ids, radix)
                    packed[kind].update(blob)
                    revived[kind] = expand(blob, width, radix)
                    check(revived[kind] == ids)
                    counts = exposure[kind]
                    counts["radix"] += len(blob)
                    counts["fixed"] += (width*source["results"][kind]["bits"]+7)//8
                    counts["keys"] += width
                for step, actor in ((3, source3), (5, source5)):
                    absent = (3 if step == 3 else 1<<direction) << (2*actor)
                    live = (42 if not direction else 21) & ~absent if step == 3 else 63 ^ absent
                    known = {s: x[s].copy() for s in range(6) if live >> s & 1}
                    expected = np.frombuffer(target.read(3*u), dtype=np.uint8).reshape(u, 3)[:, 2]
                    for kind, table in tables.items():
                        result, identified = infer(table, live, absent, known, revived[kind], req, True)
                        check(np.array_equal(result, expected))
                        check(np.all(infer(table, live, absent, known, revived[kind], req, False)[0] == 2))
                        check(np.all(infer(table, 0, 1, {}, revived[kind], req, True)[0] == 2))
                        counts = exposure[kind]
                        counts["exposed_"+str(step)] += identified
                        counts["tested"] += len(result)
                        counts["pending"] += int(np.count_nonzero(result == 2))
                        counts["yes"] += int(np.count_nonzero(result == 1))
        check(rank == 2808 and not stream.read(1) and not target.read(1))
    original = json.loads(OLD.read_bytes())["result"]
    for name, measure in exposure.items():
        check(measure["keys"] == measure["exposed_5"] == original["five"]["keys"])
        check(measure["tested"] == frozen["unique"])
        check(measure["fixed"] == original["bytes"][7 if name == "isolated" else 5])
    return dict(costs=exposure, encoded={k:v.hexdigest() for k, v in packed.items()},
                prior=digest(PREVIOUS), scopes=digest(OLD), source={
                    k:digest(ROOT/k) for k in ("palette.json", "verify.json", "replay.py")})


if __name__ == "__main__":
    check(len(sys.argv) == 4)
    start = process_time_ns(), perf_counter_ns()
    report = replay(Path(sys.argv[2]), Path(sys.argv[3]))
    cost = process_time_ns()-start[0], perf_counter_ns()-start[1]
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(dict(total=cost)), file=stream)
    print(json.dumps(report, sort_keys=True, indent=2))
