"""Value decomposition on previously evaluated tasks. No payment or identity inference."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from ..profile_edit.train import mark, duration
from . import train

st, check = train.st, train.check
p = st.panel


def gains(values):
    # Mask bit 0 adds identity evidence and bit 1 adds address evidence.
    a, b, c, d = (values[j] for j in range(4))
    return dict(identity=b-a, address=c-a, interaction=d-b-c+a, total=d-a,
                remove_identity=d-c, remove_address=d-b,
                shapley_identity=(b-a+d-c)/2, shapley_address=(c-a+d-b)/2)


def account_intervals(rows, n):
    check(all(len(v) == 4*n for v in rows.values()))
    utility = {k: p.prev.measure.utility(v[:, :10] / p.SCALE, p.prev.s.c.ASK) for k, v in rows.items()}
    rng = np.random.default_rng(24122583)
    draws = np.column_stack([j*n + rng.integers(0, n, (4000, n)) for j in range(4)])
    return {k: dict(mean=float(v.mean()), ci=np.quantile(v[draws].mean(1), [.025, .975]).tolist())
            for k, v in gains(utility).items()}


def allocate(values):
    measured = gains(values)
    total = measured["total"]
    parts = train.edit.shapley((1, 2), lambda group: values[sum(group)])
    check(parts[1] == measured["shapley_identity"] and parts[2] == measured["shapley_address"])
    check(measured["remove_identity"] + measured["remove_address"] == total + measured["interaction"])
    aliases = []
    for k in (1, 2, 3, 4, 6, 8, 16, 32, 64):
        repeated = total * F(k, k+1)
        # k copies of the identity-only evidence and one address contributor.
        group = measured["identity"] + measured["interaction"] / (k+1)
        if k <= 6:
            names = tuple(range(k+1))
            same = train.edit.shapley(names, lambda coalition: values[3 if coalition else 0])
            check(sum(same[i] for i in range(k)) == repeated)
            def split(coalition):
                return values[int(bool(coalition - {k})) + 2*int(k in coalition)]
            separate = train.edit.shapley(names, split)
            check(sum(separate[i] for i in range(k)) == group)
        aliases.append(dict(copies=k, identical_bundle_total=str(repeated), identity_only_total=str(group),
                            address_total=str(total-group), permutations_checked=k <= 6))
    return dict(exact={k: str(v) for k, v in measured.items()}, aliases=aliases,
                identical_bundle_leave_one_out=str(F(0)))


def run(repo):
    start = mark()
    proof, strategies = train.derive(repo)
    check(proof == json.loads((train.HERE/"lock.json").read_bytes()))
    old_dir = train.before.HERE
    exposed = json.loads((old_dir/"results.json").read_bytes())
    check(exposed["seed"] == sha256((old_dir/"seed.txt").read_bytes()).hexdigest())
    previous, _, _, _, inputs = train.before.prepare(repo)
    lock, plans, tools, db_type, reader = inputs
    seed = train.before.prior.parse((old_dir/"seed.txt").read_bytes())
    n = st.gen.N
    db, cases, data, _ = st.draw(repo, db_type, seed, n, previous)
    check(data == exposed["inventory"])
    host = st.d.Host(tools, db)
    forms = [st.d.form(db, c.task, cases[(i+1) % len(cases)].task.uid, "normal")
             for i, c in enumerate(cases)]
    requests = p.requests(forms, reader)
    metrics, rows, traces = {}, {}, {}
    for mask in range(4):
        rows[mask], traces[mask] = p.run(host, forms, requests, cases, "learned", strategies[mask],
                                         "normal", plans)
        metrics[mask] = p.metrics(rows[mask])
        check(metrics[mask]["unauthorized"] == 0 and F(metrics[mask]["worst_seen"]) <= p.prev.s.LIMIT)
        check(train.root(db.model_dump()) == data["database"])
    for mask, name in ((0, "ambiguous_fit"), (3, "learned")):
        previous = exposed["results"]["normal"][name]
        check(previous["metrics"] == metrics[mask] and previous["trace"] == traces[mask])
    bounds = p.prev.risk_bounds(plans, lock)[p.prev.MAIN]
    check(F(bounds["worst"]) <= p.prev.s.LIMIT)
    values = {k: F(row["exact"]) for k, row in metrics.items()}
    report = allocate(values)
    report["paired"] = account_intervals(rows, n)
    for key, val in report["paired"].items():
        check(abs(float(F(report["exact"][key]))-val["mean"]) < 1e-12)
    return dict(metrics=metrics, traces=traces, decomposition=report, elapsed=duration(start),
                public=bounds, pristine=True, sources={k: sha256((train.HERE/k).read_bytes()).hexdigest()
                for k in ("lock.json", "live.py", "../student_slots/results.json", "../student_slots/seed.txt")})


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
