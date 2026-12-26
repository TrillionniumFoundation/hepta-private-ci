"""Freeze native decisions first, then audit each distinct public mock proposal once."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall
import numpy as np

from ......data import require
from .... import fit
from ....context import adapt
from ....context.score import audit, tally, first_candidate
from ....factors.training import summarize
from ...score import extra_panel
from ..bridge import reader, bill
from .train import HERE, N, SCHEDULES, prepare
from .prices import intervals


def decide(binary, models, views):
    x = np.asarray([view.bits for view in views], bool)
    d = fit.dictionary(x)
    answers = [fit.encode(v.bits) for v in views]
    plans, ledger = {}, []
    for key, triple in models.items():
        def consume(host, live):
            status, output = host.serve(answers, tuple)
            require(status == "committed" and np.array_equal(output, first_candidate(d, live)),
                    "same native decisions")
            return np.asarray(output, int)
        a, b, joint = triple
        with reader(binary, ledger) as host:
            host.allow_mock_mms(triple)
            master = consume(host, joint)
            host.withdraw("B")
            left = consume(host, a)
        with reader(binary, ledger) as host:
            host.allow_mock_mms(triple)
            host.withdraw("A")
            right = consume(host, b)
        plans[key] = master, left, right
    return plans, bill(ledger)


def panel(binary, models, users):
    views = [u.copy().ask() for u in users]
    plans, transport = decide(binary, models, views)
    controls, meter, count = audit(users, views, plans, {})
    methods = {}
    for rule in SCHEDULES:
        name = rule.label
        rows = [[count(p) for p in plans[r, name]] for r in range(N)]
        method = {}
        for key, costs in zip(("joint", "A", "B"), zip(*rows)):
            values = tally(costs, len(views))
            values.pop("first")
            values["perfect"] = sum(item["passed"] == len(views) for item in costs)
            method[key] = values
        method["weaker"] = summarize([min(a["passed"], b["passed"]) for _, a, b in rows])
        method["total_rejections_after_withdrawal"] = sum(a["rejected"]+b["rejected"] for _, a, b in rows)
        method["average_rejected"] = method["total_rejections_after_withdrawal"]/(2*N)
        methods[name] = method
    return dict(controls=controls, audit=meter, decisions=transport, n=len(users), methods=methods)


def study(repo, binary):
    lock, timing, models = prepare(repo, binary)
    require(json.loads((HERE/"lock.json").read_text()) == lock, "retained support lock")
    start = wall()
    original, _ = fit.sources(repo)
    recipes, overlap = extra_panel(repo, original)
    lib = adapt.extended(repo)
    timing["panel_input_ns"] = wall()-start
    earlier = json.loads((HERE.parent/"results.json").read_text())
    require(overlap == earlier["overlap"], "panel exposure")
    results = {}
    for name, group in recipes.items():
        start = wall()
        item = panel(binary, models, [adapt.Scenario(lib, r) for r in group])
        timing[name+"_ns"] = wall()-start
        reference = earlier["panels"][name]
        require(item["controls"] == reference["controls"], "reference")
        for key in ("A", "B", "joint"):
            row = item["methods"]["P3"][key]
            require(all(reference["models"][key][field] == value for field, value in row.items()),
                    "P3 direct execution")
        results[name] = item
    costs = {}
    for name, row in results["large"]["methods"].items():
        train = lock["runs"][name]
        if train["passed"]["low"] == 82 and train["requests"]["high"] == 733 and all(
            item["methods"][name]["joint"]["passed"]["low"] == item["n"]
            and all(item["methods"][name][k]["failed"]["high"] == 0 and
                    item["methods"][name][k]["changed"]["high"] == 0 for k in ("A", "B"))
            for item in results.values()):
            costs[name] = (int(train["teacher"]["mean"]*2*N), row["total_rejections_after_withdrawal"])
    return dict(panels=results, overlap=overlap, teacher_intervals=intervals(costs)), timing


if __name__ == "__main__":
    result, timing = study(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
    fit.emit(result)
