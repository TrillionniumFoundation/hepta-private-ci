from dataclasses import dataclass
from ..direct_flight.simulator import check, digest
from ..direct_flight_credit.replay import COMMON, update
from ..direct_flight_delay.route import GLOBAL, USERS, accumulate, synchronize
from ..direct_flight_stream.state import merge

# E=1, P=2; a shared token is indexed by (cell,0), doubled by (cell,type).
RULES = ("none", "empty", "price", "price_merge", "joint", "joint_merge", "even", "odd",
         "double", "double_merge")
PRIMARY = "joint_merge"
COLUMNS = ("empty", "price", "empty_gain", "price_gain", "scans", "wire", "rounds", "both",
           "feasible", "peak", "trace")


def spend(rule, cell, date, kind, used):
    if rule == "none" or (rule == "empty" and kind == 2) or (rule.startswith("price") and kind == 1):
        return 0
    if rule in ("even", "odd") and (cell+date+(rule == "odd")) % 2 != kind-1:
        return 0
    key = cell, (kind if rule.startswith("double") else 0)
    if key in used:
        return 0
    used.add(key)
    # 1 merges E, 2 isolates P, 3 merges P
    return 1 if kind == 1 else 2+int(rule.endswith("merge") or rule in ("even", "odd"))


@dataclass(frozen=True, slots=True)
class Day:
    start: int
    end: int
    tickets: tuple
    choice: bytes
    flags: bytes
    wins: bytes
    publication: tuple
    second: tuple
    initial_scans: int
    extra_scans: int
    empty: int
    rounds: int
    both: int
    wire: int

    def equivalent(self, rule, index):
        used = set()
        return all(spend(rule, i, index, k, used) == decision for i, k, decision in self.tickets)


def deploy(src, batches, index, state, rule, reverse):
    opening, published, local = [state]*8, [state]*8, [state]*8
    dirty = [set() for _ in USERS]
    seen = [{} for _ in USERS]
    used, ledger = set(), set()
    choices, flags, wins = bytearray(), bytearray(), bytearray()
    events, second, publication = [], [], []
    initial_scans = extra_scans = empty = wire = rounds = 0
    for step, batch in enumerate(batches):
        masks = [(local[i] >> (slot-slot%3)) & 7 for i, (_, slot, _) in enumerate(batch)]
        arms = [1-((local[i] >> slot) & 1) for i, (_, slot, _) in enumerate(batch)]
        receipts = [src.selected(q, arms[i]) for i, (q, _, _) in enumerate(batch)]
        selected, issued, result = [0]*8, [0]*8, [0]*8
        for i, (_, _, j) in enumerate(batch):
            a, item = arms[i], receipts[i]
            initial_scans += item.scans
            selected[j] = a
            empty += item.price is None
            kind = 1 if item.price is None else 2 if a else 0
            if masks[i] and kind:
                issued[j] = spend(rule, i, index, kind, used)
                events.append((i, kind, issued[j]))
                if issued[j]:
                    check((i, kind) not in ledger, "no repeat")
                    ledger.add((i, kind))
        rounds += any(issued)
        for i, (q, _, j) in enumerate(batch):
            item, flag = receipts[i], issued[j]
            facts = item.facts
            if flag:
                other = src.selected(q, 1-arms[i])
                second.append(other.signature)
                extra_scans += other.scans
                check((flag == 1) == (item.price is None) and (flag == 1 or arms[i] == 1), "purchase type")
                result[j] = int(other.price is not None and (flag == 1 or other.price < item.price))
                if flag != 2:
                    facts = merge((facts, other.facts))
            local[i] = update(local[i], facts)
            accumulate(seen[i], dirty[i], facts)
        choices.extend(selected)
        flags.extend(issued)
        wins.extend(result)
        if (step+1) % 4 == 0:
            published, u, d = synchronize(GLOBAL, opening, published, local, seen, dirty, reverse)
            local = published.copy()
            dirty = [set() for _ in USERS]
            wire += 70+u+d
            publication.append([published[0], u, d])
    both = len(ledger)-len({i for i, kind in ledger})
    check((not both or rule.startswith("double")) and len(ledger) == len(used)
          and len(flags) == 384 and len(set(local)) == 1, "daily rights and publication")
    return Day(state, local[0], tuple(events), bytes(choices), bytes(flags), bytes(wins),
               tuple(publication), tuple(second), initial_scans, extra_scans, empty, rounds, both, wire)


def calendar(src, days, reverse):
    observed, paths, simulations = {}, {}, 0
    cache = [[] for _ in days]
    for rule in RULES:
        state = src.initial
        trajectory = []
        for j, batches in enumerate(days):
            item = next((v for v in cache[j] if v.start == state and v.equivalent(rule, j)), None)
            if item is None:
                item = deploy(src, batches, j, state, rule, reverse)
                cache[j].append(item)
                simulations += 1
            check(not item.both or rule.startswith("double"), "no shared overrun")
            trajectory.append(item)
            state = item.end
        arms = b"".join(v.choice for v in trajectory)
        flags = b"".join(v.flags for v in trajectory)
        won = b"".join(v.wins for v in trajectory)
        c = flags.count(1)
        p = flags.count(2)+flags.count(3)
        h = sum(w for f, w in zip(flags, won, strict=True) if f == 1)
        scans = src.setup["scans"]+sum(v.initial_scans for v in trajectory)
        empty = sum(v.empty for v in trajectory)
        core = digest([arms.hex(), [o for v in trajectory for o in v.publication], scans, empty])
        trace = digest([core, flags.hex(), [o for v in trajectory for o in v.second]])
        both = sum(v.both for v in trajectory)
        check(c+p <= 96+both and both <= min(c, p), "calendar bound")
        observed[rule] = [c, p, h, sum(won)-h, scans+sum(v.extra_scans for v in trajectory),
                          COMMON+sum(v.wire for v in trajectory), sum(v.rounds for v in trajectory),
                          both, 4608-empty+h, 1+int(both > 0) if c+p else 0, trace]
        paths[rule] = trajectory
    return observed, paths, simulations
