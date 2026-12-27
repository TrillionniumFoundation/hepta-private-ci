"""Independent wire calculation for the fixed trace and all replacement cases."""
from hashlib import sha256
from itertools import product, permutations
from pathlib import Path
from struct import pack, unpack
import json
import sys
from time import process_time_ns, perf_counter_ns

HERE = Path(__file__).parent
OLD = HERE.parent/"student_teacher_crosssync"
N = 2808
ORDER = tuple(permutations(range(3)))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check(yes):
    if not yes:
        raise ValueError("wire or scenario mismatch")


def check_cases(cases):
    neutral = {"still_empty", "withdraw"}
    retained = {"retained"}
    absent = {"new", "missing"}
    replaced = {"replace", "skip"}
    kinds = neutral | retained | absent | replaced
    lower = exact = 0
    for x, y in product(sorted(kinds), repeat=2):
        t = cases["table"][x+"+"+y]
        bill = {k: 15+(5 if k == "have" else 0) for k in ("empty", "have", "pull", "push")}
        alarm = False
        veto = False
        count = 0
        for item in (x, y):
            if item in neutral:
                continue
            bill["push"] += 35
            alarm = True
            if item in retained:
                continue
            bill["have"] += 35
            bill["pull"] += 42
            bill["empty"] += 35
            count += 1
            if item in replaced:
                veto = True
                bill["empty"] += 7
        check(t["bytes"] == bill and t["action"] == (alarm and not veto))
        lower += int(bill["empty"] == 15+35*count)
        exact += int(min(bill.values()) == bill["empty"])
    check(cases["counters"] == dict(covered=49, lower=lower, tied_best=exact, strict_loss=49-exact))
    return lower


def wire(stream, state, index):
    order, h = ORDER[index % 6], (index//6)%2
    g = index+1
    current = [(1, 1, 3), (1, 1, 3)]
    current += [(2-h, 1+h, 2-h)]*2
    current += [(3-2*h, 1+2*h, 3)]*3 + [(4, 4, 0)]
    absent = [3]*3
    for j, item in enumerate(current, start=1):
        if j == 7:
            absent = [3]*3
        for rank, origin in enumerate(order):
            state.update(pack("<BHH", 112 + 4*origin + absent[origin], g, j))
            state.update(pack("<BHHHHB", 80+origin, g, j, *item))
            for half in range(2):
                if item[2] & absent[origin] & (1<<half):
                    state.update(pack("<BHHH", 96+2*origin+half, g, j, item[half]))
                    state.update(stream[2*origin+half])
            if j == 3 and rank == 1:
                continue
            absent[origin] = 3 ^ item[2]
            if j == 5 and rank == 0:
                absent[origin] |= 1<<h


def verify(path):
    reference = json.loads((OLD/"results.json").read_bytes())
    data = json.loads((HERE/"results.json").read_bytes())
    check(digest(path) == reference["packet"] and data["snapshot"] == digest(OLD/"results.json"))
    for name, expected in data["files"].items():
        check(digest(HERE/name) == expected)
    lower = check_cases(data["candidates"])
    view = data["results"]
    history = json.loads((OLD/"audit.json").read_bytes())
    check(history["decisions"] == view["decisions"])
    transcript = sha256()
    jobs = 0
    with path.open("rb") as stream:
        check(stream.read(4) == b"HED1")
        for _ in range(6):
            events, u, m = unpack("<IIH", stream.read(10))
            stream.seek(4*events, 1)
            for _ in range(m):
                check(stream.read(1))
                cells = [stream.read(28) for _ in range(6)]
                wire(cells, transcript, jobs)
                stream.seek(7*u, 1)
                jobs += 1
        check(not stream.read(1))
    check(jobs == N and transcript.hexdigest() == view["wire"])
    costs = []
    for j, mandatory in enumerate((6, 0, 0, 0, 3, 1, 6, 0)):
        row = view["steps"][j]
        previous = reference["results"]["have"]["steps"][j]
        check(row == dict(previous, tx=15*N))
        check(row["commands"] == 3*N and row["replies"] == (3+mandatory)*N)
        check(row["rx"] == (30+mandatory*35)*N)
        check(row.get("data", 0) == mandatory*N)
        costs.append(45+35*mandatory)
    for name in ("commands", "replies", "rx", "tx"):
        side = {"rx": "tx", "tx": "rx"}.get(name, name)
        count = sum(r[name] for r in view["steps"])
        check(all(3*r[side] == count for r in view["writers"]))
    return dict(per_cycle=costs, exact=sum(costs), frames=16, total=sum(costs)*N,
                savings={k: v["total"]-sum(costs)*N for k, v in history["bills"].items()},
                matched_cases=lower, files={k: digest(HERE/k) for k in ("audit.py", "results.json")})


if __name__ == "__main__":
    check(len(sys.argv) == 3)
    t = process_time_ns(), perf_counter_ns()
    result = verify(Path(sys.argv[2]))
    cost = process_time_ns()-t[0], perf_counter_ns()-t[1]
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(total=cost)), file=out)
    print(json.dumps(result, sort_keys=True, indent=2))
