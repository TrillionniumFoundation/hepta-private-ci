"""Measure the actual offline SDK, native loads and byte counts on paired copies."""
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
from ..resume.score import audit
from ..score import Site
from ..retain.policy import Progress
from .gate import Gate
from .policy import Owner, First, License
from .pricing import METHODS, budget, prices
from .train import HERE, prepare

MEASURED = ("loads", "batches", "predictions", "solo", "peer", "lease_ended",
            "local_kept", "peer_removed", "owner_closed", "decisions", "covered")
COUNTERS = ("questions", "writes", "checks", "interruptions", "approved", "entered",
            "denied", "runs", "model_calls")


def controls(session):
    return (session.status, tuple(session.stats[k] for k in COUNTERS), tuple(session.next[:1]))


async def execute(binary, snapshots, user, peer, method, gate, log, clock):
    site = Site(user)
    progress = Progress(site)
    with ExitStack() as stack:
        owner = Owner(stack, binary, log, snapshots, peer, method, gate, License())
        first = First(owner)
        old = await trial(first, progress, "after_one")
        require(old.status == "rejected" and old.stats["denied"] == 1 and old.stats["writes"] == 1
                and old.stats["checks"] == 0 and len(progress.done) == 1 and first.owner is None
                and first.revision != old.revision, "closed first approval")
        mirror = site.user.copy()
        fresh, new = await owner.resume(progress, old.view)
        stats = old.stats+new.stats
        require(stats["approved"] == stats["entered"] == 2+len(progress.done)+stats["checks"]
                and stats["interruptions"] == stats["approved"]+1 and stats["denied"] == 1
                and stats["model_calls"] == stats["interruptions"]+2, "same consent budget")
    # Open only the isolated audit copy after both sessions are final.
    row = audit(user, site, old, new, progress.done)
    row.update({k: owner.stats[k] for k in MEASURED})
    row.update({k: stats[k] for k in COUNTERS})
    row.update(tasks=1, view_errors=int(fresh.view != mirror.ask()),
               refused=int(new.status == "uncertain"), conflict=int(fresh.conflict),
               requests=stats["questions"]+stats["writes"]+stats["checks"])
    for k in ("load_ns", "filter_ns"):
        clock[k] += owner.stats[k]
    trace = (row["passed"], controls(old), controls(new), tuple(progress.done),
             site.user.world.user_tools.db)
    return row, trace


async def panel(binary, snapshots, users):
    wires = {m: [] for m in METHODS}
    costs = {m: Counter() for m in METHODS}
    counts = {m: Counter() for m in METHODS}
    start = wall()
    gates = [Gate(a) for a in snapshots[:2]]
    setup = wall()-start
    for i, user in enumerate(users):
        traces = {}
        start_index = i % len(METHODS)
        for name in METHODS[start_index:]+METHODS[:start_index]:
            t = wall()
            row, traces[name] = await execute(binary, snapshots, user, "B" if i % 2 else "A",
                                              name, gates[int(i % 2 == 0)], wires[name], costs[name])
            costs[name]["service_and_audit_ns"] += wall()-t
            counts[name].update(row)
        # Compare each run in memory. Never persist the traces or the task copies.
        anchor = traces["two"]
        for name, trace in traces.items():
            counts[name].update(success_mismatch=int(trace[0] != anchor[0]),
                                approval_mismatch=int(trace[1:3] != anchor[1:3]),
                                action_mismatch=int(trace[3] != anchor[3]),
                                state_mismatch=int(trace[4] != anchor[4]))
        del traces, anchor, trace
    n, s = len(users), counts["first"]["solo"]
    results = {}
    for name, row in counts.items():
        wire = bill(wires[name])
        expected = budget(name, n, s)
        match = (row["loads"] == wire["processes"] == expected["starts"]
                 and wire["total"] == expected["wire"] and row["peer"] == expected["peer"])
        results[name] = dict(actual=row, native=wire, matches_budget=match)
    return dict(methods=results, threshold=prices(n, s)), dict(gate_setup_ns=setup, methods=costs)


def study(repo, binary):
    start = wall()
    training, timing, models = prepare(repo, binary)
    require(training == json.loads((HERE/"lock.json").read_text()), "fixed preflight rule")
    t = wall()
    old, _ = fit.sources(repo)
    recipes, overlap = extra_panel(repo, old)
    lib = adapt.extended(repo)
    users = {k: [adapt.Scenario(lib, r) for r in group] for k, group in recipes.items()}
    previous = json.loads((HERE.parent/"retain"/"results.json").read_text())
    require(overlap == previous["overlap"], "historical exposure")
    timing["loading_ns"] = wall()-t
    output = {}
    with offline():
        for key, panel_users in users.items():
            output[key], timing[key] = {}, {}
            for label, snapshots in models.items():
                output[key][label], timing[key][label] = asyncio.run(panel(binary, snapshots, panel_users))
    timing["whole_ns"] = wall()-start
    return dict(overlap=overlap, panels=output), timing


if __name__ == "__main__":
    result, timing = study(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
    fit.emit(result)
