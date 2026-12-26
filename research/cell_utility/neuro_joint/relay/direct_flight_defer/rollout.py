from collections import Counter
from dataclasses import replace

from ..direct_flight.simulator import check, digest
from ..direct_flight_credit.replay import COMMON, STRIDE, update
from ..direct_flight_delay.route import GLOBAL, USERS, accumulate, synchronize
from ..direct_flight_stream.state import merge
from ..direct_flight_shared.rollout import Day
from .rule import classify, Marker, MODES

DETAIL = ("equal", "late", "queued", "repair", "covered", "forgotten", "shadow", "up", "down", "changes",
          "clipped", "peak", "checks", "root_late", "markers", "comparisons")


def deploy(src, batches, state, mode, reverse):
    opening, shared, outgoing, local = [[state]*8 for _ in range(4)]
    dirty = [set() for _ in USERS]
    seen = [{} for _ in USERS]
    held, spent = [None]*8, [False]*8
    choices, flags, wins = bytearray(), bytearray(), bytearray()
    second, publication, detail = [], [], Counter()
    initial_scans = extra_scans = empty = wire = rounds = 0
    check(sorted(slot for batch in batches for _, slot, _ in batch) == list(range(384)), "no repeats")
    for step, batch in enumerate(batches):
        masks = [(local[i] >> (slot-slot%3)) & 7 for i, (_, slot, _) in enumerate(batch)]
        arms = [1-((local[i] >> slot) & 1) for i, (_, slot, _) in enumerate(batch)]
        receipts = [src.selected(q, arms[i]) for i, (q, _, _) in enumerate(batch)]
        selected, issued, improved = [0]*8, [0]*8, [0]*8
        for i, (_, _, j) in enumerate(batch):
            item, a = receipts[i], arms[i]
            selected[j] = a
            initial_scans += item.scans
            empty += item.price is None
            if not spent[i] and masks[i] and (item.price is None or a):
                issued[j] = 1 if item.price is None else 3
                spent[i] = True
        rounds += any(issued)
        for i, (q, slot, j) in enumerate(batch):
            flag = issued[j]
            record = receipts[i].facts
            extra = None
            if flag:
                other = src.selected(q, 1-arms[i])
                extra_scans += other.scans
                second.append(other.signature)
                improved[j] = int(other.price is not None and
                                  (flag == 1 or other.price < receipts[i].price))
                if flag == 1:
                    record = merge((record, other.facts))
                else:
                    extra = other.facts
            local[i] = update(local[i], record)
            marker = held[i]
            if marker is not None:
                detail["comparisons"] += len(record)
                if marker.key in record:
                    merge((record, {marker.key: marker.direct | 8}))
                    record = {k: v for k, v in record.items() if k != marker.key}
                    detail["shadow"] += 1
            outgoing[i] = update(outgoing[i], record)
            accumulate(seen[i], dirty[i], record)
            if extra is not None:
                key, profile = divmod(slot, 3)
                check(marker is None and list(extra) == [key] and extra[key] >= 8, "complete P")
                local[i] = update(local[i], extra)
                d = extra[key] & 7
                a = shared[i] >> (key*3) & 7
                status = classify(mode, a, profile, d)
                detail["checks"] += 1
                if status is None:
                    outgoing[i] = update(outgoing[i], extra)
                    accumulate(seen[i], dirty[i], extra)
                else:
                    m = Marker(key, profile, d, status)
                    held[i] = Marker.read(m.word())
                    detail[status] += 1
                    detail["markers"] += 1
                    if status == "late":
                        detail["queued"] += int(bool(i) and key in dirty[i])
                        detail["root_late"] += i == 0
        choices.extend(selected)
        flags.extend(issued)
        wins.extend(improved)
        if (step+1) % 4:
            continue
        if step == 47:
            for i, m in enumerate(held):
                if m is None or m.kind == "equal":
                    continue
                if shared[i] >> (m.key*3) & 7 == m.direct:
                    detail["covered"] += 1
                elif mode == "defer":
                    final = {m.key: 8 | m.direct}
                    accumulate(seen[i], dirty[i], final)
                    outgoing[i] = update(outgoing[i], final)
                    detail["repair"] += 1
                else:
                    detail["forgotten"] += 1
        old = shared[0]
        shared, u, d = synchronize(GLOBAL, opening, shared, outgoing, seen, dirty, reverse)
        outgoing, local = shared.copy(), shared.copy()
        for i, marker in enumerate(held):
            if marker is not None:
                local[i] = update(shared[i], {marker.key: marker.direct | 8})
        dirty = [set() for _ in USERS]
        wire += 70+u+d
        x = old ^ shared[0]
        changes = ((x | (x >> 1) | (x >> 2)) & STRIDE).bit_count()
        check(d == 7*min(2*changes, 48), "broadcast")
        detail.update(up=u, down=d, changes=changes, clipped=int(changes > 24))
        detail["peak"] = max(detail["peak"], changes)
        publication.append([shared[0], u, d])
    check(len(set(shared)) == 1 and sum(spent) == len(second) <= 8, "daily boundary")
    check(detail["late"] == detail["covered"]+detail["repair"]+detail["forgotten"], "disposition")
    return Day(state, shared[0], (), bytes(choices), bytes(flags), bytes(wins), tuple(publication),
               tuple(second), initial_scans, extra_scans, empty, rounds, 0, wire), detail


def compare(today, base, stats, earlier):
    check(replace(today, publication=base.publication, wire=base.wire) == base,
          "equal answers, decisions, costs except wire, common terminal")
    check(stats["changes"] == earlier["changes"], "same change count")
    check(stats["up"]-earlier["up"] <= 2*stats["queued"], "uplink excess")
    check(stats["down"]-earlier["down"] <= 14*stats["late"], "broadcast excess")
    if not (stats["clipped"] or earlier["clipped"]):
        check(stats["down"] == earlier["down"], "unclipped broadcast")


def calendar(src, days, reverse):
    observed, paths, bills = {}, {}, {}
    for mode in MODES:
        state = src.initial
        trajectory = []
        ledger = []
        for j, batches in enumerate(days):
            item, details = deploy(src, batches, state, mode, reverse)
            if mode in ("equal", "defer"):
                compare(item, paths["always"][j], details, bills["always"][j])
            ledger.append(details)
            trajectory.append(item)
            state = item.end
        arms = b"".join(v.choice for v in trajectory)
        flags = b"".join(v.flags for v in trajectory)
        won = b"".join(v.wins for v in trajectory)
        c, p = flags.count(1), flags.count(3)
        h = sum(w for f, w in zip(flags, won, strict=True) if f == 1)
        scans = src.setup["scans"]+sum(v.initial_scans for v in trajectory)
        empty = sum(v.empty for v in trajectory)
        core = digest([arms.hex(), [o for v in trajectory for o in v.publication], scans, empty])
        trace = digest([core, flags.hex(), [o for v in trajectory for o in v.second]])
        check(c+p <= 96, "calendar bound")
        observed[mode] = [c, p, h, sum(won)-h, scans+sum(v.extra_scans for v in trajectory),
                          COMMON+sum(v.wire for v in trajectory), sum(v.rounds for v in trajectory),
                          0, 4608-empty+h, int(c+p > 0), trace]
        paths[mode], bills[mode] = trajectory, ledger
    details = {}
    for mode in MODES:
        rows = bills[mode]
        stats = [max(v[k] for v in rows) if k == "peak" else sum(v[k] for v in rows) for k in DETAIL]
        xp, xa = paths[mode], paths["always"]
        details[mode] = dict(stats=stats, shifted=sum(a[0] != b[0] for x, y in zip(xp, xa, strict=True)
                            for a, b in zip(x.publication, y.publication, strict=True)),
                            day_mismatch=sum(x.end != y.end for x, y in zip(xp, xa, strict=True)),
                            changed_arms=sum(a != b for x, y in zip(xp, xa, strict=True)
                                             for a, b in zip(x.choice, y.choice, strict=True)))
    return observed, paths, details
