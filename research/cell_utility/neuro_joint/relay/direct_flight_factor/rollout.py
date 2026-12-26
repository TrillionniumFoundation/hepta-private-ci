from ..direct_flight.simulator import check, digest
from ..direct_flight_credit.replay import COMMON, update
from ..direct_flight_delay.route import GLOBAL, USERS, accumulate, synchronize
from ..direct_flight_stream.state import merge
from ..direct_flight_shared.rollout import Day

MODES = ("00", "01", "10", "11", "day")


def deploy(src, batches, index, state, mode, reverse, decisions, evidence):
    immediate = mode in ("10", "11", "day")
    publish = mode in ("01", "11")
    opening, shared, outgoing, local = [[state]*8 for _ in range(4)]
    dirty = [set() for _ in USERS]
    seen = [{} for _ in USERS]
    private = [{} for _ in USERS]
    spent = [False]*8
    choices, flags, wins = bytearray(), bytearray(), bytearray()
    second, publication = [], []
    initial_scans = extra_scans = empty = wire = rounds = 0
    for step, batch in enumerate(batches):
        masks = [(local[i] >> (slot-slot%3)) & 7 for i, (_, slot, _) in enumerate(batch)]
        arms = [1-((local[i] >> slot) & 1) for i, (_, slot, _) in enumerate(batch)]
        receipts = [src.selected(q, arms[i]) for i, (q, _, _) in enumerate(batch)]
        selected, issued, improved = [0]*8, [0]*8, [0]*8
        for i, (_, slot, j) in enumerate(batch):
            item, a = receipts[i], arms[i]
            ok = item.price is not None
            selected[j] = a
            initial_scans += item.scans
            empty += not ok
            available = not spent[i]
            if available and masks[i] and (not ok or a):
                issued[j] = (2+int(publish)) if ok else 1
                spent[i] = True
            if decisions is not None:
                decisions.append((index, step, i, slot, masks[i], a, bool(issued[j]), ok, available))
        rounds += any(issued)
        for i, (q, slot, j) in enumerate(batch):
            flag = issued[j]
            ordinary = receipts[i].facts
            extra = {}
            if flag:
                other = src.selected(q, 1-arms[i])
                extra_scans += other.scans
                second.append(other.signature)
                improved[j] = int(other.price is not None and
                                  (flag == 1 or other.price < receipts[i].price))
                if flag == 1:
                    ordinary = merge((ordinary, other.facts))
                else:
                    extra = other.facts
                    check(arms[i] == 1 and list(extra) == [slot//3] and extra[slot//3] >= 8,
                          "complete P mask")
                    if mode == "day":
                        private[i] = merge((private[i], extra))
            if evidence is not None:
                for is_price, changes in ((False, ordinary), (True, extra)):
                    for key, mask in changes.items():
                        evidence[key].append((index, step, i, mask, is_price))
            if extra:
                both = merge((ordinary, extra))
            else:
                both = ordinary
            local[i] = update(local[i], both if immediate else ordinary)
            sent = both if publish else ordinary
            outgoing[i] = update(outgoing[i], sent)
            accumulate(seen[i], dirty[i], sent)
        choices.extend(selected)
        flags.extend(issued)
        wins.extend(improved)
        if (step+1) % 4 == 0:
            shared, u, d = synchronize(GLOBAL, opening, shared, outgoing, seen, dirty, reverse)
            outgoing = shared.copy()
            local = shared.copy()
            if mode == "day":
                for i in USERS:
                    merge((seen[i], private[i]))
                    local[i] = update(shared[i], private[i])
            dirty = [set() for _ in USERS]
            wire += 70+u+d
            publication.append([shared[0], u, d])
    check(len(set(shared)) == 1 and sum(spent) == len(second) <= 8, "daily boundary")
    return Day(state, shared[0], (), bytes(choices), bytes(flags), bytes(wins), tuple(publication),
               tuple(second), initial_scans, extra_scans, empty, rounds, 0, wire)


def calendar(src, days, reverse):
    observed, paths, history = {}, {}, {}
    evidence = [[] for _ in range(128)]
    for mode in MODES:
        decisions = [] if mode in ("11", "day") else None
        state = src.initial
        trajectory = []
        for j, batches in enumerate(days):
            item = deploy(src, batches, j, state, mode, reverse, decisions,
                          evidence if mode == "11" else None)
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
        check(c+p <= 96, "calendar bound")
        observed[mode] = [c, p, h, sum(won)-h, scans+sum(v.extra_scans for v in trajectory),
                          COMMON+sum(v.wire for v in trajectory), sum(v.rounds for v in trajectory),
                          0, 4608-empty+h, int(c+p > 0), trace]
        paths[mode] = trajectory
        if decisions is not None:
            history[mode] = decisions
    return observed, paths, history, evidence
