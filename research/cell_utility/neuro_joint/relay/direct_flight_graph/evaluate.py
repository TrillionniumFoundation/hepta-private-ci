import numpy as np

from ..direct_flight.gate import choices, metrics
from ..direct_flight.run import elapsed, new_times, paired_examples, profile, query, tick
from ..direct_flight.simulator import check, digest, fingerprint, independent
from .graph import position
from .wire import action


def comparisons(rows, modes):
    rng = np.random.default_rng(1906401)
    n = len(rows)//18
    check(n == 64 and len(rows) == 1152, "held groups")
    boot = rng.integers(n, size=(20_000, n))
    successes = {name: np.array([r["cheap"][m[name]] for r, m in zip(rows, modes, strict=True)])
                 for name in modes[0]}
    successes["coin"] = np.array([sum(r["cheap"])/2 for r in rows])

    def compare(a, b):
        gain = successes[a]-successes[b]
        by = gain.reshape(n, 18).mean(axis=1)
        low, high = np.quantile(by[boot].mean(axis=1), [.025, .975])
        return dict(delta=float(gain.mean()), wins=int((gain > 0).sum()), losses=int((gain < 0).sum()),
                    ties=int((gain == 0).sum()), low=float(low), high=float(high))

    primary = {k: compare("full", k) for k in successes if k != "full"}
    removed = {k: {b: compare(k, b) for b in ("transfer", "trained")}
               for k in successes if k.startswith(("removed", "direct_train"))}
    return dict(primary=primary, removed=removed,
                pass_composition=all(k["low"] > 0 for k in primary.values()),
                pass_after_removal=any(all(v["low"] > 0 for v in arm.values()) for arm in removed.values()))


def verify_witnesses(world, rows, projected):
    audit = {}
    for key in ("A", "D", "E"):
        audit[key] = dict(both=0, neither=0, direct_only=0, via_only=0,
                          exact=[0, 0], dearer=[0, 0], unknown_possible=[0, 0])
    for row in rows:
        q = row["request"]
        data = independent(world.records, q)
        check([digest(d) for d in data] == row["signatures"], "verifier candidate identity")
        i = position(q, world.codes, world.dates)
        for key, counts in audit.items():
            d, t = projected[key]
            counts[("neither", "direct_only", "via_only", "both")[(i in d)+2*(i in t)]] += 1
            for j, known in enumerate((d, t)):
                current = {p for p, _ in data[j]}
                if i in known:
                    check(known[i] in current, "valid retained witness price")
                    counts["exact" if known[i] == min(current) else "dearer"][j] += 1
                elif current:
                    counts["unknown_possible"][j] += 1
    return audit


def execute(world, rows, tables, frozen, clocks):
    tools = world.fresh()
    state = frozen["fingerprints"]["state"]
    check(fingerprint(tools) == state, "replay state")
    times = new_times()
    times["lookup"] = []
    decisions, trace = [], []
    for j, row in enumerate(rows):
        q = row["request"]
        cell = (j//18) % 8
        start = tick()
        i = position(q, world.codes, world.dates)
        arm = action(tables["full"][cell], i)
        times["lookup"].append(elapsed(start))
        found, scans, raw = query(tools, q, arm, times)
        times["end_to_end"].append(elapsed(start))
        signature = digest(found)
        check((signature, scans, raw) == (row["signatures"][arm], row["scans"][arm], row["raw"][arm]),
              "receiver output")
        trace.append([arm, signature, scans, raw])
        options = choices(row, frozen["model"], world.codes, world.dates)
        options.update({k: action(x[cell], i) for k, x in tables.items()})
        check(options["full"] == arm, "deployed table")
        decisions.append(options)
    check(fingerprint(tools) == state and digest(world.records) == world.original, "state preserved")
    clocks["replay"] = {k: profile(v) for k, v in times.items()}
    return decisions, dict(trace=digest(trace), calls=len(trace), scans=sum(t[2] for t in trace),
                           transfers=sum(t[0] for t in trace))


def evaluate(world, prior, baseline, aggregate, projected, tables, order, clocks):
    rows, fingerprint_held = paired_examples(world, False, order, clocks)
    check(fingerprint_held == baseline["fingerprints"] and digest(prior) == baseline["training"],
          "prior held run")
    start = tick()
    audit = verify_witnesses(world, rows, projected)
    clocks["witness_check"] = elapsed(start)
    decisions, receipt = execute(world, rows, tables, prior, clocks)
    start = tick()
    totals = metrics(rows, decisions)
    for key, row in baseline["summary"]["methods"].items():
        check(totals["methods"][key] == row, "prior ledger")
    for key in tables:
        check(sum(m[key] for m in decisions) == aggregate["tables"][key]["held_transfer"], "decision lock")
    check(totals["methods"]["full"]["scans"] == receipt["scans"] and
          aggregate["tables"]["full"]["held_transfer"] == receipt["transfers"], "execution ledger")
    comparisons_out = comparisons(rows, decisions)
    clocks["comparison"] = elapsed(start)
    return dict(audit=audit, decisions=totals, actual=receipt, comparisons=comparisons_out)
