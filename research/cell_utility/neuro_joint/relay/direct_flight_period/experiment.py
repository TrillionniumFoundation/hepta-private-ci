from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest
from ..direct_flight_credit.replay import COMMON
from ..direct_flight_delay.route import SEEDS, assignment
from ..direct_flight_stream.state import DAYS, schedule
from .policy import CONTROLS, FIXED, NAMES, ORDER, RULES, decide, recheck, summary
from .rollout import deploy, round_schedule, verified

FIELDS = ("periods", "feasible", "scans", "extra", "extra_scans", "wire", "control", "telemetry",
          "all_bytes", "calls", "external_gap", "oracle_gap", "unknown", "path")


def execute(name, seed, source, tasks, batches, cache, reverse, paired):
    family, rule = CONTROLS.get(name, ("fixed", None))
    history, decisions, commitments = [], [], []
    morning = (source.initial,)*8
    totals = dict(feasible=0, scans=source.setup["scans"], extra=0, extra_scans=0, control=0,
                  telemetry=0, wire=COMMON, unknown=0)
    groups = [0]*64
    actual_score = oracle_gap = 0
    for j, day in enumerate(DAYS):
        choice = FIXED[name] if family == "fixed" else decide(family, rule, history)
        decisions.append(choice)
        reports = {}
        for k in [choice]+([other for other in ORDER if other != choice] if family == "verified" else []):
            key = j, morning, k
            if key not in cache:
                cache[key] = deploy(source, morning, batches[j], k, reverse)
            reports[k] = cache[key]
        used = reports[choice]
        totals["feasible"] += used.count
        totals["scans"] += used.scans
        totals["wire"] += used.wire
        if family != "fixed":
            totals["control"] += 42
        if family == "verified":
            signal, extra, scans, unknown = verified(reports, choice)
            totals["extra"] += extra
            totals["extra_scans"] += scans
            totals["unknown"] += unknown
            totals["telemetry"] += used.reports
            actual_score += signal[choice]
            oracle_gap += max(signal.values())-signal[choice]
        elif family == "own":
            signal = {choice: used.count*10000-used.wire}
            totals["telemetry"] += 42
        else:
            signal = {}
        history.append(signal)
        commitments.append([used.trace, used.wire, choice, signal, [v.trace for v in reports.values()]])
        morning = used.end
        if paired:
            # These fields never enter decisions or updates.
            for q, arm in zip(tasks[j], used.actions, strict=True):
                groups[source.roster[q.origin, q.dest]//2] += source.truth[q][arm]
            if family == "verified":
                score = {k: 10000*sum(source.truth[q][a] for q, a in zip(tasks[j], d.actions, strict=True))
                         -d.wire for k, d in reports.items()}
                check(all(signal[k] == score[k]-score[1] for k in ORDER), "unknowns cancel")
    if family != "fixed":
        recheck(name, decisions, history)
    totals.update(periods=decisions, path=digest(commitments), calls=4860+totals["extra"],
                  all_bytes=totals["wire"]+totals["control"]+totals["telemetry"],
                  external_gap=(max(sum(h[k] for h in history) for k in ORDER)-actual_score
                                if family == "verified" else None),
                  oracle_gap=oracle_gap if family == "verified" else None)
    return totals, groups


def perform(source, reverse, times, paired=False):
    tasks = [schedule(source.world.held, day) for day in DAYS]
    observed, exact, unique = [], [], 0
    t = tick()
    for seed in SEEDS:
        orders, _ = assignment(seed)
        batches = [round_schedule(qs, order, source.roster)
                   for qs, order in zip(tasks, orders, strict=True)]
        panel, groups, cache = {}, {}, {}
        for name in NAMES:
            panel[name], groups[name] = execute(name, seed, source, tasks, batches, cache, reverse, paired)
        observed.append({name: [row[k] for k in FIELDS] for name, row in panel.items()})
        exact.append(groups)
        unique += len(cache)
    times["rollout"] = elapsed(t)
    return dict(seeds=list(SEEDS), columns=list(FIELDS), policies=observed,
                daily_computations=unique, histories={rule: summary(rule) for rule in RULES}), exact
