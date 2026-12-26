"""Frozen ask-order comparisons, with original training separate from all other panels."""
import asyncio
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter_ns, process_time_ns

from host.native_cell.exercise import offline
from .......data import require
from ..... import simulator
from ..observation.fixture import Fixtures, extra, reason
from ..transfer.roster import gather, HERE as PRIOR
from . import policy as p
from .runner import approved, direct
from .service import Service, evaluate, fixture, normalized

HERE = Path(__file__).resolve().parent
PRICES = ((1, 0), (2, 0), (4, 0), (1, 1), (2, 1), (4, 1))


def now():
    return perf_counter_ns(), process_time_ns()


def elapsed(start):
    real, cpu = now()
    return Counter(wall_ns=real-start[0], cpu_ns=cpu-start[1])


def speed(data, records):
    return [t for t in records if data.reasons[reason(t)] == 2]


def training(repo, clocks):
    t = now()
    data = Fixtures(repo, "train")
    tariff = fixture(repo, data)
    records = speed(data, data.items)
    require(len(records) == 27, "training population")
    clocks["training_setup"] = elapsed(t)
    rows, charges, fit_time = [], {k: Counter() for k in p.DIRECT}, Counter()
    for item in records:
        _, site = data.sample(item)
        batch = {}
        for arm in p.DIRECT:
            start = now()
            service = Service(site, tariff, arm, None)
            direct(service, arm, None)
            charges[arm].update(elapsed(start))
            batch[arm] = service
        site.unchanged()
        observed = {k: evaluate(v, item, batch["D"]) for k, v in batch.items()}
        rows.append((int(batch["D"].away), observed))
    clocks["teaching"] = charges
    start = now()
    table = p.fit(rows)
    tariffs = prices(rows, rows)
    fit_time.update(elapsed(start))
    clocks["fit"] = fit_time
    # These are in-sample estimates, reusing the actual executions above.
    for away, row in rows:
        for arm in ("global", "learn"):
            row[arm] = row[p.select(arm, away, table)]
    lock = dict(setup=3, roster=len(records), table=table, prices=tariffs, sample=summary(rows))
    return data, tariff, table, lock, rows


def prices(teaching, observations):
    results = {}
    for bar_price, extra_price in PRICES:
        model = p.fit(teaching, bar_price, extra_price)
        def cost(z):
            return z["reads"]+(bar_price-1)*z["bars"]+extra_price*z["attached"]
        fees = Counter()
        for away, values in observations:
            for arm in p.ARMS:
                fees[arm] += cost(values[p.select(arm, away, model)])
            fees["oracle"] += min(cost(values[k]) for k in p.CANDIDATES)
        results[f"{bar_price},{extra_price}"] = dict(table=model, fees=fees)
    return results


def summary(rows):
    scores, location = {arm: Counter() for arm in p.ARMS}, {k: Counter() for k in ("home", "away")}
    pairs = {k: {base: Counter() for base in ("N", "P", "H", "global")} for k in p.ARMS}
    worst = Counter()
    for away, results in rows:
        region = location["away" if away else "home"]
        region["tasks"] += 1
        for arm in p.ARMS:
            row = results[arm]
            scores[arm].update(row)
            region[arm] += row["reads"]
            worst[arm] = max(worst[arm], row["reads"])
            for base, paired in pairs[arm].items():
                delta = row["reads"]-results[base]["reads"]
                paired.update(fewer=int(delta < 0), equal=int(delta == 0), more=int(delta > 0), extra=delta)
    return dict(totals=scores, location=location, paired=pairs, worst=worst,
                oracle=sum(min(v[k]["reads"] for k in p.CANDIDATES) for _, v in rows))


async def replay(records, data, tariff, model, teaching, with_sdk, clocks):
    rows = []
    fees = {k: Counter() for k in p.ARMS} if with_sdk else {}
    times = {k: Counter() for k in p.ARMS}
    sdk = {k: Counter() for k in p.ARMS} if with_sdk else {}
    check = Counter()
    init = Counter()
    for item in records:
        start = now()
        _, site = data.sample(item)
        init.update(elapsed(start))
        batch = {}
        for arm in p.ARMS:
            start = now()
            shell = Service(site, tariff, arm, model)
            host = direct(shell, arm, model)
            times[arm].update(elapsed(start))
            if with_sdk:
                start = now()
                independent = Service(site, tariff, arm, model)
                other, actual = await approved(independent, arm, model)
                sdk[arm].update(elapsed(start))
                require(host.history == other.history and normalized(shell) == normalized(independent)
                        and shell.actual == independent.actual and shell.device_steps == independent.device_steps,
                        "same calls, replies and complete state in direct and real SDK")
                fees[arm].update(actual)
            batch[arm] = shell
        site.unchanged()
        start = now()
        scores = {k: evaluate(v, item, batch["D"]) for k, v in batch.items()}
        check.update(elapsed(start))
        rows.append((int(batch["D"].away), scores))
    clocks.update(initialize=init, direct=times, sdk=sdk, verify=check)
    return dict(readings=summary(rows), sdk=fees, prices=prices(teaching, rows))


def run(repo, stage):
    start = now()
    require(stage in ("train", "test"), "phase")
    clocks = {}
    data, tariff, model, lock, rows = training(repo, clocks)
    clocks["training_total"] = elapsed(start)
    if stage == "train":
        return lock, clocks
    require(lock == json.loads((HERE/"lock.json").read_text()), "same training and choice")
    t = now()
    parts = json.loads(extra(repo, "split_tasks.json"))
    tasks = json.loads(simulator.blob(repo, "tasks.json"))
    held = speed(data, [t for t in tasks if t["id"] in set(parts["test"])])
    more = speed(data, [t for t in tasks if t["id"] not in set(parts["base"])])
    transfer, _, panel = gather(repo)
    require(panel == json.loads((PRIOR/"panel.json").read_text()), "previous exposure")
    seen = speed(data, transfer)
    require((len(held), len(more), len(seen)) == (9, 218, 64)
            and {t["id"] for t in seen} < {t["id"] for t in more}, "all known panels")
    clocks["inventory"] = elapsed(t)
    results = {}
    with offline():
        for key, records, sdk in (("held", held, True), ("extra", more, False), ("seen", seen, True)):
            clocks[key] = {}
            results[key] = asyncio.run(replay(records, data, tariff, model, rows, sdk, clocks[key]))
    clocks["total"] = elapsed(start)
    return results, clocks


if __name__ == "__main__":
    report, timing = run(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(report, sort_keys=True, indent=2))
    print(json.dumps(timing, sort_keys=True, indent=2), file=sys.stderr)
