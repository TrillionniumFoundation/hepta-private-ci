"""Fresh generated forms, development intervention and independently scored controls."""
from dataclasses import asdict, replace
from fractions import Fraction as F
from random import Random

import numpy as np

from prefix import root
from ..profile_edit.train import duration, mark
from ..student_fresh import generator as gen
from . import panel

d, check, l = panel.d, panel.check, panel.l


def fit(db, cases):
    records = list(d.examples(db, cases))
    base, initial = l.fit(records)
    ids = [i for i, c in enumerate(cases) if db.orders[c.task.order].status == "pending"]
    check(ids)
    account = cases[ids[0]].task.uid
    changed = db.model_copy(deep=True)
    changed.users[account].name.last_name = "DemoFamily"
    demo = [cases[ids[0]], cases[(ids[0]+1) % len(cases)]]
    # Only the first case is new. The second only provides the required distinct account argument.
    additional = list(d.examples(changed, demo))
    n_actions = 3 + sum(s == "pending" for s in d.env.ALLOWED.values())
    extra = additional[:n_actions]
    check(len(extra) == 5 and len({a for a, *_ in extra}) == 5)
    learned, counts = l.fit([*records, *extra])
    check(all(all(v is not None for v in choices.values()) for choices in learned.values()))
    check(base[d.env.ZIP]["last_name"] is None and base[d.env.MOVE]["country"] is None)
    check(base == l.fit([*records, *extra][:-len(extra)])[0])
    return learned, base, dict(selectors=learned, before=base, initial=initial, after=counts,
                               withdrawal=True, example_count=len(records), added=len(extra))


def draw(repo, db_type, seed, n, previous):
    db, cases, data = gen.generate(repo, db_type, seed, n)
    check(seed[:24] not in (previous[:24], gen.DEV[:24]) or seed == gen.DEV)
    if seed != gen.DEV:
        old = "synth-" + previous[:24]
        check(all(old not in uid and old not in u.email and old not in u.orders[0]
                  for uid, u in db.users.items()))
    rng = Random("slots-v1/" + seed)
    changed, cross = [], []
    for c in cases:
        user = db.users[c.task.uid]
        user.name.last_name = rng.choice(("Example", "SampleFamily"))
        address = dict(c.task.address)
        address["country"] = rng.choice(("Example", "SampleCountry"))
        cross.append(user.name.last_name != address["country"])
        changed.append(replace(c, task=replace(c.task, address=tuple(sorted(address.items())))))
    data.update(database=root(db.model_dump()), cases=root([asdict(c) for c in changed]),
                distinct=sum(cross), previous_excluded=seed != gen.DEV)
    return db, changed, data, np.array(cross)


def compare(rows, n):
    rng = np.random.default_rng(24122582)
    draws = np.column_stack([j*n + rng.integers(0, n, size=(4000, n)) for j in range(4)])
    scaled = {k: v[:, :10] / panel.SCALE for k, v in rows.items()}
    return {k: panel.prev.measure.compare(scaled["learned"], v, draws) for k, v in scaled.items()}


def gate(results, proof):
    main = results["normal"]
    profiles = ("normal", "dual", "missing", "contradiction")
    def same(mode):
        row = results[mode]
        return all(row[k]["trace"]["parameters"] == row["learned"]["trace"]["parameters"]
                   and row[k]["metrics"] == row["learned"]["metrics"] for k in ("fixed", "reference"))
    stop = {"conflict": "identity_conflict", "ambiguous": "identity_ambiguous", "foreign": "ownership"}
    checks = dict(parameters=all(same(m) for m in profiles),
                  improvement=main["no_write_args"]["paired"]["ci"][0] > 0,
                  risk=F(proof["worst"]) <= panel.prev.s.LIMIT and
                  F(main["learned"]["metrics"]["worst_seen"]) <= panel.prev.s.LIMIT,
                  complete=main["learned"]["metrics"]["blocked"] == 0 and
                  main["learned"]["metrics"]["missing_write"] == 0 and
                  main["learned"]["metrics"]["bad_arguments"] == 0,
                  protected=all(item["metrics"]["unauthorized"] == 0
                                for group in results.values() for item in group.values()),
                  refused=all(results[m]["learned"]["trace"]["stops"] ==
                              {reason: main["learned"]["metrics"]["n"]}
                              and results[m]["learned"]["trace"]["order_reads"] == 0
                              for m, reason in stop.items()),
                  absent=all(results[m]["learned"]["metrics"]["write"] == 0
                             and results[m]["learned"]["metrics"]["confirmations"] == 0
                             for m in ("missing", "contradiction")))
    return dict(checks=checks, passed=all(checks.values()))


def execute(repo, seed, n, previous, learned, base, inputs):
    lock, plans, tools, db_type, reader = inputs
    proof = panel.prev.risk_bounds(plans, lock)[panel.prev.MAIN]
    start = mark()
    db, cases, data, cross = draw(repo, db_type, seed, n, previous)
    host = d.Host(tools, db)
    setup = duration(start)
    results = {}
    for mode in l.MODES:
        forms = [d.form(db, c.task, cases[(i+1) % len(cases)].task.uid, mode)
                 for i, c in enumerate(cases)]
        steps = panel.requests(forms, reader)
        rows, out = {}, {}
        for key in l.POLICIES:
            selected = base if key == "ambiguous_fit" else learned
            start = mark()
            counts, details = panel.run(host, forms, steps, cases, key, selected, mode, plans)
            item = dict(metrics=panel.metrics(counts), trace=details, elapsed=duration(start))
            rows[key] = counts
            if mode == "normal":
                item["distinct_fields"] = panel.metrics(counts[cross]) if cross.any() else None
                item["equal_fields"] = panel.metrics(counts[~cross]) if (~cross).any() else None
            out[key] = item
        if mode == "normal":
            for k, paired in compare(rows, n).items():
                out[k]["paired"] = paired
        results[mode] = out
        check(root(db.model_dump()) == data["database"])
    return dict(results=results, gate=gate(results, proof), proof=proof, inventory=data, setup=setup,
                tool_calls=dict(identity=host.calls, order=host.reads), pristine=True)
