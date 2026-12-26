"""Order stress. No access to the second search in a deployed policy."""
from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest
from ..direct_flight_credit.replay import COMMON
from ..direct_flight_delay.route import assignment
from ..direct_flight_implicit.rule import decide
from ..direct_flight_midday.half import ORDER, State, half
from ..direct_flight_midday.selection import choice
from ..direct_flight_period.rollout import deploy, round_schedule
from ..direct_flight_stream.state import DAYS, schedule

ORDERS = tuple(range(-1, 16))
SEEDS = (-1, 0, 1, 2)
FIXED = {f"k{k}": (k, k) for k in ORDER} | {"k4_8": (4, 8)}
NAMES = ("private", "daily", "lag", "fresh", "delayed")+tuple(FIXED)
FIELDS = ("first", "second", "wire", "scans", "feasible", "trace")
BILL = 4860000+COMMON


def reorder(items, j, day):
    if j == -1:
        return list(items)
    keys = [digest(["flight-arrival-v1", j, day, q.origin, q.dest, q.profile]) for q in items]
    check(len(set(keys)) == len(items), "arrival tie")
    out = [q for _, q in sorted(zip(keys, items, strict=True))]
    check(out != items and set(out) == set(items), "arrival order")
    return out


def trajectory(src, tasks, batches, name, reverse, cache):
    current = (src.initial,)*8
    history, previous = [], None
    actions, transcript, charges, states, first, second = [], [], [], [], [], []
    scans, feasible = src.setup["scans"], 0

    def segment(i, side, state, k):
        key = (i, side, state, k)
        if key not in cache:
            bs = batches[i][24*side:24*side+24]
            cache[key] = half(src, state, bs, k, reverse)
        return cache[key]

    for d, day in enumerate(DAYS):
        if name == "private":
            private = deploy(src, current, batches[d], 0, reverse)
            actions.append(private.actions)
            transcript.append(private.trace)
            charges.append(0)
            scans += private.scans
            feasible += private.count
            current = private.end
            first.append(0)
            second.append(0)
            continue
        x = current[0]
        check(len(set(current)) == 1, "global boundary")
        if name in ("daily", "lag"):
            k = decide("primary" if name == "daily" else "lag", day, history)
        else:
            k = FIXED[name][0] if name in FIXED else 4
        if k not in ORDER:
            # K=16 or 48 cannot be split at round 24 without changing the protocol.
            check(name in ("daily", "lag") and k in (16, 48), "full-day fallback")
            day_run = deploy(src, current, batches[d], k, reverse)
            current = day_run.end
            first.append(k)
            second.append(k)
            history.append((x ^ current[0]).bit_count())
            actions.append(day_run.actions)
            charges.append(day_run.wire)
            scans += day_run.scans
            feasible += day_run.count
            states.append(current[0])
            transcript.append([day_run.trace, history[-1], current[0]])
            continue
        pre = segment(d, 0, State(x, x), k)
        h = (x ^ pre.end.published).bit_count()
        if name in ("fresh", "delayed"):
            last = choice(name, h, previous, d)
        else:
            last = FIXED[name][1] if name in FIXED else k
        post = segment(d, 1, pre.end, last)
        first.append(k)
        second.append(last)
        previous = h
        history.append((x ^ post.end.published).bit_count())
        current = (post.end.published,)*8
        actions.append(pre.actions+post.actions)
        charges.append(pre.wire+post.wire)
        feasible += pre.feasible+post.feasible
        scans += pre.scans+post.scans
        states.append(post.end.published)
        transcript.append([pre.trace, post.trace, h, history[-1], current[0]])
    check(all(len(qs) == len(a) == 384 for qs, a in zip(tasks, actions, strict=True)), "action roster")
    obs = [first, second, COMMON+sum(charges), scans, feasible, digest(transcript)]
    return obs, states, actions, charges


def perform(src, reverse, times, scored=False):
    t = tick()
    panels, outcomes, fingerprints = [], [], []
    old = [schedule(src.world.held, day) for day in DAYS]
    used = [set() for _ in DAYS]
    count = 0
    for j in ORDERS:
        tasks = [reorder(qs, j, d) for qs, d in zip(old, DAYS, strict=True)]
        signatures = [digest([vars(q) for q in qs]) for qs in tasks]
        for known, token in zip(used, signatures, strict=True):
            check(token not in known, "distinct daily arrivals")
            known.add(token)
        fingerprints.append(digest(signatures))
        rows, exact = [], []
        for seed in SEEDS:
            permutations, _ = assignment(seed)
            batches = [round_schedule(qs, order, src.roster)
                       for qs, order in zip(tasks, permutations, strict=True)]
            cache, observed, terminals, scores = {}, {}, [], {}
            for name in NAMES:
                obs, states, actions, charges = trajectory(src, tasks, batches, name, reverse, cache)
                observed[name] = obs
                if states:
                    terminals.append(states)
                if scored:
                    groups = [0]*64
                    wins = []
                    for qs, aa in zip(tasks, actions, strict=True):
                        daily = 0
                        for q, arm in zip(qs, aa, strict=True):
                            success = src.truth[q][arm]
                            groups[src.roster[q.origin, q.dest]//2] += success
                            daily += success
                        wins.append(daily)
                    scores[name] = (groups, wins, charges)
            count += len(cache)
            widths = [len(set(x)) for x in zip(*terminals, strict=True)]
            rows.append(dict(policies=observed, widths=widths))
            exact.append(scores)
        panels.append(rows)
        outcomes.append(exact)
    times["rollout"] = elapsed(t)
    return dict(fields=list(FIELDS), orders=list(ORDERS), seeds=list(SEEDS), panels=panels,
                order_digests=fingerprints, half_runs=count, private_days=17*4*12), outcomes
