"""Replay the registered methods. Task data enters only after the training lock."""
import asyncio
from collections import Counter
from contextlib import ExitStack
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall

from host.native_cell.exercise import offline
from .......data import require
from ..... import fit
from .....context import adapt
from ....score import extra_panel
from ...bridge import bill
from ..adapter import trial
from ..score import Site
from ..resume.score import audit
from .algebra import equations, crossing
from .policy import Initial, Progress, renewed
from .train import HERE, prepare

ARMS = ("P3_six", "P3_one", "P3_zero", "P3_two", "P3_first",
        "R9_six", "R9_zero", "R9_first", "rule_zero")
PAIRS = (("P3_one", "P3_six"), ("P3_zero", "P3_six"), ("P3_two", "P3_zero"),
         ("P3_first", "P3_six"), ("P3_first", "P3_two"), ("P3_first", "rule_zero"),
         ("R9_zero", "R9_six"), ("R9_first", "R9_zero"), ("R9_first", "rule_zero"))


async def execute(binary, masks, mode, peer, user, wire):
    site = Site(user)
    progress = Progress(site)
    with ExitStack() as stack:
        reader = Initial(stack, binary, wire, masks, peer, mode)
        old = await trial(reader, progress, "after_one")
        require(old.status == "rejected" and old.stats["denied"] == 1 and old.stats["writes"] == 1
                and old.stats["checks"] == 0 and len(progress.done) == 1, "confirmed prefix only")
        mirror = site.user.copy()
        action = mode
        if mode == "first":
            action = "original" if reader.solo else "zero"
        cycle, run = await renewed(reader.renew(), progress, None if mode == "six" else old.view,
                                   action, receipt=True, active=True, retained=mode != "six", stable=True)
    # No evaluation data is available to the policy. Open the independent copy afterwards.
    current = mirror.ask()
    row = audit(user, site, old, run, progress.done)
    counted = old.stats+run.stats
    row.update(tasks=1, used_joint=int(reader.joint), preflight=int(mode == "first"),
               local_without_peer=int(reader.solo), original=int(cycle.from_original),
               conflict=int(cycle.conflict), skipped_confirmed=cycle.omitted,
               no_consensus=int(run.status == "uncertain"),
               view_mismatch=int(current != cycle.view), audit_questions=current.count,
               requests=counted["questions"]+counted["writes"]+counted["checks"])
    for k in ("questions", "writes", "checks", "approved", "entered", "denied",
              "model_calls", "interruptions", "runs"):
        row[k] = counted[k]
    row["completed"] = int(run.status == "completed")
    row["incomplete_requests"] = (1-row["passed"])*row["requests"]
    require(row["entered"] == row["approved"] == 2+len(progress.done)+row["checks"]
            and row["denied"] == 1 and row["runs"] == 2 and row["interruptions"]+2 == row["model_calls"]
            and row["writes"] == len(progress.done), "real approvals and effects")
    return row, old.view, current


def paired(x, y):
    a, b = x["passed"], y["passed"]
    return dict(both=a*b, only_left=a*(1-b), only_right=b*(1-a), neither=(1-a)*(1-b),
                requests_delta=x["requests"]-y["requests"],
                both_delta=a*b*(x["requests"]-y["requests"]),
                approvals_delta=x["approved"]-y["approved"])


async def panel(binary, models, users):
    wire = {k: [] for k in ARMS}
    times = Counter()
    totals = {k: Counter() for k in ARMS}
    pairs = {a+"-"+b: Counter() for a, b in PAIRS}
    geometry = {name: Counter() for name in models}
    planes = {k: [equations(live) for live in snapshots[:2]] for k, snapshots in models.items()}
    for i, user in enumerate(users):
        peer = "B" if i % 2 else "A"
        rows = {}
        views = {}
        for key in ARMS:
            model, method = key.split("_")
            start = wall()
            row, initial, current = await execute(binary, models.get(model), method, peer, user, wire[key])
            times[key] += wall()-start
            rows[key] = row
            views[key] = (initial, current)
            totals[key].update(row)
        for a, b in PAIRS:
            pairs[a+"-"+b].update(paired(rows[a], rows[b]))
        # Only the auditor compares supported sets across methods.
        for k, count in geometry.items():
            initial, current = views[k+"_six"]
            label = crossing(planes[k][int(peer == "A")], fit.encode(initial.bits),
                             fit.encode(current.bits))
            count[label] += 1
            local, after = label in ("both", "loss"), label in ("both", "gain")
            count["preflight_mismatch"] += int(rows[k+"_first"]["local_without_peer"] != local)
            count["six_mismatch"] += int(rows[k+"_six"]["passed"] != after)
            count["union_mismatch"] += int(rows[k+"_first"]["passed"] != (local or after))
            count["different_states"] += int(any(views[arm] != (initial, current) for arm in ARMS))
    return dict(arms=totals, pairs=pairs, transition=geometry,
                native={key: bill(log) for key, log in wire.items()}), dict(times)


def study(repo, binary):
    start = wall()
    training, timing, models = prepare(repo, binary)
    require(training == json.loads((HERE/"lock.json").read_text()), "training-only lock")
    t = wall()
    old, _ = fit.sources(repo)
    recipes, overlap = extra_panel(repo, old)
    lib = adapt.extended(repo)
    panels = {k: [adapt.Scenario(lib, r) for r in group] for k, group in recipes.items()}
    prior = json.loads((HERE.parent/"accounting"/"results.json").read_text())
    require(overlap == prior["overlap"], "registered historical overlap")
    timing["panel_load_ns"] = wall()-t
    output = {}
    with offline():
        for k, users in panels.items():
            output[k], timing[k+"_ns"] = asyncio.run(panel(binary, models, users))
    timing["study_ns"] = wall()-start
    return dict(overlap=overlap, panels=output), timing


if __name__ == "__main__":
    result, timing = study(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
    fit.emit(result)
