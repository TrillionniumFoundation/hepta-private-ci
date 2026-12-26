from itertools import combinations

from ..direct_flight.simulator import check, digest
from ..direct_flight_credit.replay import COMMON, STRIDE, update
from ..direct_flight_stream.state import DAYS, merge

PERIODS = (1, 2, 4, 8, 12, 16, 24, 48)
PATTERNS = ("global", "fixed", "random", "adaptive")
SEEDS = tuple(range(-1, 16))
USERS = tuple(range(8))
GLOBAL = (USERS,)


def split(group):
    rest = tuple(i for i in USERS if i not in group)
    return tuple(sorted((tuple(sorted(group)), rest)))


PARTITIONS = tuple(split((0,)+other) for other in combinations(range(1, 8), 3))
FIXED = PARTITIONS[0]


def adaptive(start, evidence, requested):
    weights = [[0]*8 for _ in USERS]
    for i in USERS:
        for j in USERS:
            if i != j:
                changed = update(start[j], evidence[i]) ^ start[j]
                weights[i][j] = (changed & requested[j]).bit_count()

    def count(parts):
        return sum(weights[i][j] for group in parts for i in group for j in group if i != j)

    return max(PARTITIONS, key=count)


def assignment(seed):
    permutations, divisions = [], []
    for day in DAYS:
        permutations.append([
            USERS if seed == -1 else tuple(sorted(USERS,
                key=lambda i: digest(["user-order-v1", seed, day, step, i]))) for step in range(48)])
        divisions.append(split(sorted(USERS, key=lambda i: digest(["group-v1", seed, day, i]))[:4]))
    return permutations, divisions


def accumulate(seen, dirty, facts):
    for i, value in facts.items():
        old = seen.get(i, 0)
        new = old | value
        check((old < 8 or old == new) and (value < 8 or value == new), "daily record conflict")
        if old != new:
            seen[i] = new
            dirty.add(i)


def synchronize(groups, start, published, provisional, seen, dirty, reverse):
    sent = [{j: seen[i][j] for j in dirty[i]} for i in USERS]
    up = 2*sum(len(v) for v in sent[1:])
    down = 0
    next_table = [None]*8
    for group in groups:
        order = tuple(reversed(group)) if reverse else group
        changed = merge(sent[i] for i in order)
        cumulative = merge(seen[i] for i in order)
        for i in group:
            value = update(published[i], changed)
            check(value == update(provisional[i], changed) == update(start[i], cumulative),
                  "day, block and provisional equality")
            next_table[i] = value
            if i:
                d = value ^ published[i]
                changes = ((d | (d >> 1) | (d >> 2)) & STRIDE).bit_count()
                down += min(2*changes, 48)
    return next_table, up, down


def path(rows, initial, setup, schedule, pattern, k=0, reverse=False):
    shared = pattern in PATTERNS
    check((shared and k in PERIODS) or (not shared and pattern in ("private", "frozen") and k == 0),
          "sharing pattern")
    orders, random = schedule
    table = [initial]*8
    per_pair = [0]*64
    scans, feasible = setup, 0
    actions, outcomes = bytearray(), bytearray()
    active = GLOBAL if pattern == "global" else FIXED
    total_up = total_down = transfers = switches = final = exchanges = 0
    adapted = []
    for j, daily in enumerate(rows):
        if pattern == "random":
            active = random[j]
        if shared:
            switches += int(j > 0 and active != previous)
            previous = active
        start = published = table.copy()
        pending = [set() for _ in USERS]
        seen = [{} for _ in USERS]
        requested = [0]*8
        for r, batch in enumerate(daily):
            order = orders[j][r]
            options = [0]*8
            scored = [0]*8
            for i, ix in enumerate(order):
                row = batch[ix]
                arm = 1 ^ ((table[i] >> row.slot) & 1)
                options[ix] = arm
                requested[i] |= 1 << row.slot
            for i, ix in enumerate(order):
                row, arm = batch[ix], options[ix]
                facts = row.evidence[arm]
                if pattern != "frozen":
                    table[i] = update(table[i], facts)
                if shared:
                    accumulate(seen[i], pending[i], facts)
                scans += row.scans[arm]
                transfers += arm
                feasible += row.feasible[arm]
                scored[ix] = row.cheap[arm]
                per_pair[row.group] += scored[ix]
            actions.extend(options)
            outcomes.extend(scored)
            if shared and (r+1) % k == 0:
                published, up, down = synchronize(active, start, published, table, seen, pending, reverse)
                table = published.copy()
                pending = [set() for _ in USERS]
                total_up += up
                total_down += down
                final = 70+up+down
                exchanges += 1
        if pattern == "adaptive" and j < len(DAYS)-1:
            active = adaptive(start, seen, requested)
            adapted.append(PARTITIONS.index(active))
    check(exchanges == (576//k if shared else 0), "publication count")
    return dict(actions=bytes(actions), outcomes=bytes(outcomes), groups=per_pair, cheap=sum(per_pair),
                feasible=feasible, scans=scans, transfers=transfers, up=total_up, down=total_down,
                wire=COMMON+70*exchanges+total_up+total_down, terminal=final,
                switches=switches, adapted=adapted)
