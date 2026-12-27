"""Reconstruct frames, committed status, partial failures and publication from the fixture."""
from collections import Counter
from hashlib import sha256
from itertools import permutations
from pathlib import Path
from struct import unpack, pack
from time import process_time_ns, perf_counter_ns
import sys
import json
import numpy as np

ROOT = Path(__file__).parent
K = 2808
ROUTES = tuple(permutations(range(3)))
FLOW = dict(push=16, pull=32, have=48)


def require(ok):
    if not ok:
        raise ArithmeticError("unexpected recovery transcript")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def signature(half, stage):
    a = (2, 1, 2) if half == 0 else (1, 2, 1)
    b = (3, 1, 3) if half == 0 else (1, 3, 3)
    return ((0, 0, 0), (1, 1, 3), (1, 1, 3), a, a, b, b, b, (4, 4, 0))[stage]


def owner(pos, stage):
    return 2 if pos == 1 and stage == 3 else stage


def availability(h, stage, pos):
    if stage in (0, 8):
        return set()
    if stage == 4 or (stage == 3 and pos != 1) or (stage == 5 and pos == 0):
        return {1-h}
    return {0, 1}


def wires(raw, g, h, route, step, contexts):
    versions = signature(h, step)
    current = {i for i in (0, 1) if versions[2] & (1 << i)}
    for rank, s in enumerate(route):
        last = signature(h, owner(rank, step-1))
        cached = set() if step == 7 else availability(h, step-1, rank)
        known = sum(1 << i for i in cached)
        for policy, code in FLOW.items():
            out = contexts[policy]
            out.update(pack("<BHH", code+s, g, step))
            if policy == "have":
                out.update(pack("<HHB", *last[:2], known))
            out.update(pack("<BHHHHB", 80+s, g, step, *versions))
            needed = current if policy == "push" else current-cached
            if policy == "pull" and rank == 1 and step == 3:
                needed = set()
            for i in sorted(needed):
                if policy == "pull":
                    out.update(pack("<BHHH", 64+2*s+i, g, step, versions[i]))
                out.update(pack("<BHHH", 96+2*s+i, g, step, versions[i]))
                out.update(raw[2*s+i])


def model(rows, slots, demand):
    tally = [0]*290
    for slot in slots:
        body = rows[slot]
        for k in range(0, 28, 7):
            for i in body[k:k+6]:
                tally[i+145*body[k+6]] += 1
    codes = np.array([2 if n else int(bool(a)) for a, n in zip(tally[:145], tally[145:], strict=True)])
    preds = np.zeros(len(demand), dtype=np.int64)
    for x in demand.T:
        preds = np.where(codes[x]>0, codes[x], preds)
    return bytes(tally), codes, preds == 1


def recover(raw, g, demand, expected, stages, trace, contexts):
    h, route = (g-1)//6%2, ROUTES[(g-1)%6]
    memo = {}

    def evaluate(key):
        if key not in memo:
            memo[key] = model(raw, key, demand)
        return memo[key]

    for step, info in enumerate(stages, 1):
        wires(raw, g, h, route, step, contexts)
        slots = tuple(sorted(2*s+i for j, s in enumerate(route) for i in availability(h, step, j)))
        tally, codes, actions = evaluate(slots)
        if step in (3, 5):
            want = tuple(k for k in range(6) if step == 5 or k%2 != h)
            _, whole, signed = evaluate(want)
            info["unsafe_keys"] += int(np.count_nonzero(codes != whole))
            info["unsafe_queries"] += int(np.count_nonzero(actions != signed))
            info["withheld"] += len(demand)
        else:
            if step != 4:
                require(np.array_equal(actions, ((expected >> (7 if step != 8 else 0)) & 1)))
            info["queries"] += len(demand)
            info["yes"] += int(actions.sum())
            trace.update(np.packbits(actions).tobytes())
        trace.update(pack("<HH", g, step))
        for s in range(3):
            trace.update(pack("<HHB", *signature(h, owner(route.index(s), step))))
        trace.update(tally)

def protocol(mode, observations):
    rows = []
    for i, observation in enumerate(observations):
        step = i+1
        bodies = (6, 6, 3, 3, 6, 6, 6, 0)[i] if mode == "push" else (6, 0, 0, 0, 3, 1, 6, 0)[i]
        need = (6, 0, 0, 0, 3, 1, 6, 0)[i]
        get = bodies if mode == "pull" else 0
        sent = 3*(10 if mode == "have" else 5) + 7*get
        reply = 30+35*bodies
        row = Counter(observation)
        row.update(tx=sent*K, rx=reply*K, commands=(3+get)*K, replies=(3+bodies)*K,
                   data=bodies*K, keys=145*K)
        row["blocked" if step in (3, 5) else "open"] += K
        if step in (3, 4):
            row["withdrawn_at_catalog"] += (2 if step == 3 else 3)*K
        lost = int(step == 3 and mode == "push") + int(step == 5)
        row.update(data_applied=(need-int(step == 5))*K,
                   data_repeat=(bodies-need-int(step == 3 and mode == "push"))*K)
        row.update(dropped=(lost+int(step == 3))*K, lost_bytes=(35*lost+10*int(step == 3))*K)
        if step in (1, 3):
            rounds = K-(step == 1)
            row.update(local_late=6*rounds, local_bytes=135*rounds)
        if step in (5, 7):
            row.update(local_late=3*K, local_bytes=30*K)
        if step == 6:
            row.update(local_repeat=K, local_bytes=35*K)
        if step == 7:
            row.update(checkpoint=19*K)
        rows.append(row)
    return rows


def main(packet):
    log = json.loads((ROOT/"results.json").read_bytes())
    require(digest(packet) == log["packet"])
    for k, v in log["files"].items():
        require(digest(ROOT/k) == v)
    g = 0
    states = [Counter() for _ in range(8)]
    decision = sha256()
    contexts = {method: sha256() for method in FLOW}
    with packet.open("rb") as f:
        require(f.read(4) == b"HED1")
        for _ in range(6):
            count, n, m = unpack("<IIH", f.read(10))
            f.seek(4*count, 1)
            for j in range(m):
                g += 1
                width = f.read(1)[0]
                rows = [f.read(28) for _ in range(6)]
                demands = np.frombuffer(f.read(n*6), dtype=np.uint8).reshape(n, 6)
                require(int(demands.max()) <= width)
                labels = np.frombuffer(f.read(n), dtype=np.uint8)
                recover(rows, g, demands, labels, states, decision, contexts)
        require(not f.read(1) and g == K)
    bills = {}
    for mode, transcript in contexts.items():
        report = log["results"][mode]
        require(report["decisions"] == decision.hexdigest())
        require(report["wire"] == transcript.hexdigest())
        rows = protocol(mode, states)
        for v, w in zip(rows, report["steps"], strict=True):
            require(v == Counter(w))
        pool = sum(rows, Counter())
        for writer in report["writers"]:
            require({k: 3*v for k, v in writer.items()} ==
                    dict(rx=pool["tx"], tx=pool["rx"], commands=pool["commands"], replies=pool["replies"]))
        bills[mode] = dict(per_cycle=[(r["tx"]+r["rx"])//K for r in rows],
                           total=pool["tx"]+pool["rx"], local=pool["local_bytes"],
                           drops=pool["lost_bytes"], payloads=pool["data"])
    return dict(writers=3, jobs=K, decisions=decision.hexdigest(), stages=states, bills=bills,
                files={name: digest(ROOT/name) for name in ("audit.py", "results.json")})


if __name__ == "__main__":
    require(len(sys.argv) == 3)
    t = process_time_ns(), perf_counter_ns()
    result = main(Path(sys.argv[2]))
    complete = process_time_ns()-t[0], perf_counter_ns()-t[1]
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(dict(total=complete)), file=stream)
    print(json.dumps(result, indent=2, sort_keys=True))
