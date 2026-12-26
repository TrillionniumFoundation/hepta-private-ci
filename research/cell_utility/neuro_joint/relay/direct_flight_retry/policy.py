from ..direct_flight.simulator import check, digest
from ..direct_flight_credit.replay import COMMON, update
from ..direct_flight_delay.route import GLOBAL, USERS, accumulate, synchronize
from ..direct_flight_stream.state import merge

RULES = ("direct", "conditional", "all")
POLICIES = {"none": ("none", False)} | {k+("_merge" if m else "_isolated"): (k, m)
                                        for k in RULES for m in (False, True)}
PERIODS = (4, 1)
PRIMARY = "conditional_merge"
FIELDS = ("extra", "rounds", "max_batch", "direct_retry", "transfer_retry", "extra_scans",
          "first_scans", "empty", "feasible", "rescued", "up", "down", "wire", "calls",
          "primary_path", "path")


def decide(rule, triples, profiles, arms, feasible):
    check(rule in ("none",)+RULES, "trigger")
    result = []
    for window, slot, action, ok in zip(triples, profiles, arms, feasible, strict=True):
        check(0 <= window <= 7 and 0 <= slot < 3 and action == 1-((window >> slot) & 1),
              "frozen query")
        result.append(not ok and (rule == "all" or (rule in ("direct", "conditional") and action == 0)
                                  or (rule == "conditional" and window != 0)))
    return tuple(result)


def path(src, batches, k, policy, reverse, trigger=decide):
    rule, combine = POLICIES[policy]
    current = [src.initial]*8
    arms, retries, primary, second = bytearray(), bytearray(), [], []
    extra = rounds = max_batch = d_retry = t_retry = extra_scans = 0
    scans, empty, rescued, up, down = src.setup["scans"], 0, 0, 0, 0
    for daily in batches:
        opening, published = current.copy(), current.copy()
        seen = [{} for _ in USERS]
        dirty = [set() for _ in USERS]
        for step, batch in enumerate(daily):
            triples = tuple((current[i] >> (slot-slot%3)) & 7 for i, (_, slot, _) in enumerate(batch))
            profiles = tuple(slot % 3 for _, slot, _ in batch)
            action = tuple(1-((m >> p) & 1) for m, p in zip(triples, profiles, strict=True))
            chosen = [src.selected(q, action[i]) for i, (q, _, _) in enumerate(batch)]
            valid = tuple(v.price is not None for v in chosen)
            flags = trigger(rule, triples, profiles, action, valid)
            check(len(flags) == 8 and not any(r and ok for r, ok in zip(flags, valid)), "retry scope")
            alternate = [src.selected(q, 1-action[i]) if flags[i] else None
                         for i, (q, _, _) in enumerate(batch)]
            n = sum(flags)
            extra += n
            rounds += bool(n)
            max_batch = max(max_batch, n)
            ordered, issued = [0]*8, [0]*8
            for i, (_, _, ix) in enumerate(batch):
                item, retry = chosen[i], alternate[i]
                ordered[ix] = action[i]
                issued[ix] = int(flags[i])
                scans += item.scans
                empty += not valid[i]
                facts = item.facts
                if retry is not None:
                    extra_scans += retry.scans
                    d_retry += action[i] == 0
                    t_retry += action[i] == 1
                    rescued += retry.price is not None
                    second.append(retry.signature)
                    if combine:
                        facts = merge((facts, retry.facts))
                current[i] = update(current[i], facts)
                accumulate(seen[i], dirty[i], facts)
            arms.extend(ordered)
            retries.extend(issued)
            if (step+1) % k == 0:
                published, u, d = synchronize(GLOBAL, opening, published, current, seen, dirty, reverse)
                current = published.copy()
                dirty = [set() for _ in USERS]
                up += u
                down += d
                primary.append([current[0], u, d])
        check(not any(dirty) and len(set(current)) == 1, "daily merge")
    check(len(arms) == len(retries) == 4608 and d_retry+t_retry == extra == sum(retries), "requests")
    base = digest([arms.hex(), primary, scans, empty])
    values = [extra, rounds, max_batch, d_retry, t_retry, extra_scans, scans, empty,
              4608-empty+rescued, rescued, up, down, COMMON+up+down+70*(576//k), 4860+extra,
              base, digest([base, retries.hex(), second])]
    return values, bytes(arms), bytes(retries)
