from dataclasses import dataclass
from ..direct_flight.simulator import check, digest
from ..direct_flight_credit.replay import COMMON, update
from ..direct_flight_delay.route import GLOBAL, USERS, accumulate, synchronize
from ..direct_flight_stream.state import merge
from ..direct_flight_retry.policy import decide

POLICIES = ("none", "uncapped", "conditional", "direct", "all")
FIELDS = ("calls", "wire", "extra", "rounds", "scans", "feasible", "rescued", "path", "peak_cell_day")
COST = 4860000+COMMON


@dataclass(frozen=True, slots=True)
class Daily:
    end: int
    actions: bytes
    issued: bytes
    wire: int
    scans: int
    feasible: int
    rescued: int
    rounds: int
    peak: int
    evidence: tuple
    alternate: tuple
    first_scans: int
    empty: int
    any_conditional: bool
    any_direct: bool


def play(src, batches, x, name, reverse):
    opening, published, current = [x]*8, [x]*8, [x]*8
    seen, dirty = [{} for _ in USERS], [set() for _ in USERS]
    counts = [0]*8
    earlier = set()
    ledger, alternate = [], []
    actions, issued = bytearray(), bytearray()
    wire = scans = rescue = rounds = empty = initial = 0
    conditional = direct = False
    rule = "conditional" if name == "uncapped" else name
    for step, batch in enumerate(batches):
        masks = tuple((current[i] >> (slot-slot%3)) & 7 for i, (_, slot, _) in enumerate(batch))
        profiles = tuple(q.profile for q, _, _ in batch)
        arms = tuple(1-((m >> p) & 1) for m, p in zip(masks, profiles, strict=True))
        receipts = [src.selected(q, arms[i]) for i, (q, _, _) in enumerate(batch)]
        ok = tuple(v.price is not None for v in receipts)
        ask = decide(rule, masks, profiles, arms, ok)
        buy = [a and (name == "uncapped" or counts[i] == 0) for i, a in enumerate(ask)]
        for i, valid in enumerate(ok):
            if valid:
                eligible = False
            else:
                conditional |= masks[i] != 0
                direct |= arms[i] == 0
                eligible = name == "all" or (name == "direct" and arms[i] == 0)
                eligible |= name in ("uncapped", "conditional") and bool(masks[i])
            check(buy[i] == (eligible and (i not in earlier or name == "uncapped")), "right")
        secondary = [src.selected(q, 1-arms[i]) if buy[i] else None for i, (q, _, _) in enumerate(batch)]
        rounds += any(buy)
        charged, chosen = [0]*8, [0]*8
        for i, (_, _, pos) in enumerate(batch):
            first, second = receipts[i], secondary[i]
            chosen[pos] = arms[i]
            charged[pos] = int(buy[i])
            initial += first.scans
            empty += not ok[i]
            facts = first.facts
            if second is not None:
                counts[i] += 1
                earlier.add(i)
                scans += second.scans
                rescue += second.price is not None
                alternate.append(second.signature)
                facts = merge((facts, second.facts))
            current[i] = update(current[i], facts)
            accumulate(seen[i], dirty[i], facts)
        actions.extend(chosen)
        issued.extend(charged)
        if (step+1) % 4 == 0:
            published, u, d = synchronize(GLOBAL, opening, published, current, seen, dirty, reverse)
            current = published.copy()
            dirty = [set() for _ in USERS]
            wire += 70+u+d
            ledger.append([published[0], u, d])
    check(len(actions) == 384 and sum(issued) == sum(counts) and len(set(current)) == 1,
          "published and paid")
    check(name == "uncapped" or max(counts) <= 1, "daily cap")
    return Daily(current[0], bytes(actions), bytes(issued), wire, initial+scans, 384-empty+rescue,
                 rescue, rounds, max(counts), tuple(ledger), tuple(alternate), initial, empty,
                 conditional, direct)


def calendar(src, days, reverse):
    records, observed, simulations = {}, {}, 0
    for name in POLICIES:
        x = src.initial
        trajectory = []
        for i, batches in enumerate(days):
            if name in ("conditional", "direct"):
                baseline = records["none"][i]
                start = records["none"][i-1].end if i else src.initial
                if start == x and not getattr(baseline, "any_"+name):
                    trajectory.append(baseline)
                    x = baseline.end
                    continue
            if name == "conditional":
                free = records["uncapped"][i]
                start = records["uncapped"][i-1].end if i else src.initial
                if start == x and free.peak <= 1:
                    trajectory.append(free)
                    x = free.end
                    continue
            if name == "uncapped" and not records["none"][i].any_conditional:
                start = records["none"][i-1].end if i else src.initial
                if start == x:
                    trajectory.append(records["none"][i])
                    x = records["none"][i].end
                    continue
            today = play(src, batches, x, name, reverse)
            simulations += 1
            trajectory.append(today)
            x = today.end
        records[name] = trajectory
        a = b"".join(d.actions for d in trajectory)
        f = b"".join(d.issued for d in trajectory)
        first = src.setup["scans"]+sum(d.first_scans for d in trajectory)
        core = digest([a.hex(), [v for d in trajectory for v in d.evidence], first, sum(d.empty for d in trajectory)])
        transcript = digest([core, f.hex(), [v for d in trajectory for v in d.alternate]])
        observed[name] = [4860+sum(f), COMMON+sum(d.wire for d in trajectory), sum(f),
                          sum(d.rounds for d in trajectory), src.setup["scans"]+sum(d.scans for d in trajectory),
                          sum(d.feasible for d in trajectory), sum(d.rescued for d in trajectory),
                          transcript, max(d.peak for d in trajectory)]
    return observed, records, simulations
