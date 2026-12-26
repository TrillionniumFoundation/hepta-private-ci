from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest
from ..direct_flight_arrival.rollout import BILL, FIELDS, NAMES as BASELINES, trajectory
from ..direct_flight_credit.replay import COMMON
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_midday.half import State, half
from ..direct_flight_stream.state import DAYS

PAIRS = {"k4_24": (4, 24), "k2_24": (2, 24), "k1_24": (1, 24)}
NAMES = BASELINES+tuple(PAIRS)
PRIMARY = "k2_24"
RESULT = ("cheap", "net", "harm", "raw_harm", "worst_group_640000", "daily_net")


def fixed(src, batches, name, reverse):
    a, b = PAIRS[name]
    charges, states, actions, trace = [], [], [], []
    scans, feasible = src.setup["scans"], 0
    x = src.initial
    for day in batches:
        u = half(src, State(x, x), day[:24], a, reverse)
        v = half(src, u.end, day[24:], b, reverse)
        charges.append(u.wire+v.wire)
        actions.append(u.actions+v.actions)
        x = v.end.published
        states.append(x)
        trace.append([u.trace, v.trace, x])
        scans += u.scans+v.scans
        feasible += u.feasible+v.feasible
    return [[a]*12, [b]*12, COMMON+sum(charges), scans, feasible, digest(trace)], states, actions, charges


def perform(src, reverse, paired, times):
    t = tick()
    panels, exact = [], []
    segments = 0
    for seed in SEEDS:
        tasks, batches = inputs(src, seed)
        cache, observations, terminals, outcomes = {}, {}, [], {}
        private = None
        for name in NAMES:
            if name in PAIRS:
                details = fixed(src, batches, name, reverse)
                segments += 24
            else:
                details = trajectory(src, tasks, batches, name, reverse, cache)
            obs, states, actions, charges = details
            observations[name] = obs
            if states:
                terminals.append(states)
            if paired:
                daily = []
                groups = [0]*64
                for qs, arms, wire in zip(tasks, actions, charges, strict=True):
                    hits = 0
                    for q, arm in zip(qs, arms, strict=True):
                        hit = src.truth[q][arm]
                        groups[src.roster[q.origin, q.dest]//2] += hit
                        hits += hit
                    daily.append(hits*10000-wire)
                check(sum(daily)-BILL == sum(groups)*10000-obs[2]-4860000, "totals")
                if name == "private":
                    private = groups
                check(private is not None, "private comparator")
                delta = [g-p for g, p in zip(groups, private, strict=True)]
                margins = [640000*x-obs[2]+COMMON for x in delta]
                outcomes[name] = [sum(groups), sum(daily)-BILL, sum(m < 0 for m in margins),
                                  sum(x < 0 for x in delta), min(margins), daily]
        segments += len(cache)
        panels.append(dict(policies=observations, widths=[len(set(v)) for v in zip(*terminals, strict=True)]))
        exact.append(outcomes)
    times["rollout"] = elapsed(t)
    return dict(setup=src.setup, seeds=list(SEEDS), fields=list(FIELDS),
                panels=panels, half_runs=segments), exact


def compare(rows, prior):
    base = []
    old_scores = []
    pair = prior["pairs"].index(list(PAIRS[PRIMARY]))
    for seed, row, old in zip(SEEDS, rows, prior["rows"], strict=True):
        check(seed == old["seed"] and old["ceilings"] is not None, "paired roles")
        hits = sum(daily[pair][0] for daily in old["daily"])
        wire = COMMON+sum(day[pair][1]+day[pair][2]+70*day[pair][3] for day in old["daily"])
        old_scores.append([hits, wire, 10000*hits-4860000-wire])
        base.append(row[PRIMARY])
    contrasts = {}
    for k in NAMES:
        margins = [v[1]-row[k][1] for v, row in zip(base, rows, strict=True)]
        avg = sum(margins[1:])/16
        dates = [sum(row[PRIMARY][-1][j]-row[k][-1][j] for row in rows[1:])/16 for j in range(len(DAYS))]
        check(avg == sum(dates), "date values")
        contrasts[k] = dict(original=margins[0], mean=avg, minimum=min(margins[1:]),
                            maximum=max(margins[1:]), wins=sum(s > 0 for s in margins[1:]),
                            ties=margins[1:].count(0), dates=dates,
                            worst_omission=min(avg-u for u in dates))
    passed = (all(contrasts[k]["mean"] > 0 for k in ("k4", "k2", "private"))
              and contrasts["private"]["minimum"] >= 0 and contrasts["k4"]["worst_omission"] > 0)
    return dict(fields=list(RESULT), rows=rows, earlier=old_scores, contrasts=contrasts, passed=passed)
