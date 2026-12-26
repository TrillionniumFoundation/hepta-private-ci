"""Proposal refresh on the same user state, with post-execution terminal checks."""
import asyncio
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall

from host.native_cell.exercise import offline
from .......data import require
from ..... import fit
from .....context import adapt
from ....score import extra_panel
from ...bridge import reader, bill
from ..adapter import EXTRA, trial
from ..score import Site
from .recover import recover
from .train import HERE, prepare


def totals(stats):
    return stats["questions"]+stats["writes"]+stats["checks"]


def audit(old, site, before, after, steps):
    expected = fit.hand(before.view.bits)
    planned = [i for i in range(9) if expected & (1 << i)]
    if before.view.abroad and not before.view.preference:
        planned.append(EXTRA)
    passed, count, goal = adapt.execute(old, before.view, expected, True)
    require(passed and count == len(planned), "strict reference")
    good = after.status == "completed"
    hit = good and site.user.terminal()
    equal = good and site.user.world.user_tools.db == goal
    matched = planned == steps
    repeated = len(set(steps)) != len(steps)
    return dict(assertion_failures=int(good and not hit), drift=int(good and not equal),
                wrong_sequence=int(good and not matched), repeated=int(repeated),
                passed=int(hit and equal and matched and not repeated),
                partial=int(bool(steps) and not good))


async def scenarios(binary, models, panels):
    ledger, baseline, output = [], {}, {}
    with reader(binary, ledger) as host:
        host.allow_mock_mms(models["R9"])
        for key, users in panels.items():
            total = Counter()
            for u in users:
                site = Site(u)
                session = await trial(host, site, "full")
                require(session.status == "completed" and site.audit(u, session), "R9 initial completion")
                total.update(session.stats)
                total["calls"] += totals(session.stats)
            baseline[key] = dict(total)
    for key in ("P3", "R9"):
        for moment in ("expired", "after_one"):
            summary = {k: Counter() for k in ("A", "B", "both")}
            for i, u in enumerate(panels["large"]):
                source = "A" if i % 2 == 0 else "B"
                site = Site(u)
                with reader(binary, ledger) as host:
                    host.allow_mock_mms(models[key])
                    old, new, done, same, duplicates = await recover(host, site, source, moment)
                require(len(done) == old.stats["writes"]+new.stats["writes"],
                        "all changes accounted for")
                row = audit(u, site, old, new, done)
                row.update(runs=1, same_proposal=int(same), blocked_repeat=duplicates,
                           refused=int(new.status == "uncertain"), completed=int(new.status == "completed"))
                for prefix, episode in (("old", old), ("fresh", new)):
                    row[prefix+"_calls"] = totals(episode.stats)
                    for name in ("interruptions", "questions", "writes", "checks", "blocked",
                                 "approved", "denied", "model_calls", "entered"):
                        row[prefix+"_"+name] = episode.stats[name]
                summary[source].update(row)
                summary["both"].update(row)
            output[key+"_"+moment] = {name: dict(count) for name, count in summary.items()}
    return dict(baseline=baseline, groups=output, pipe=bill(ledger))


def study(repo, binary):
    report, timing, models = prepare(repo, binary)
    require(report == json.loads((HERE/"lock.json").read_text()), "R9 paired training lock")
    start = wall()
    old, _ = fit.sources(repo)
    recipes, overlap = extra_panel(repo, old)
    lib = adapt.extended(repo)
    panels = {k: [adapt.Scenario(lib, item) for item in group] for k, group in recipes.items()}
    timing["inputs_ns"] = wall()-start
    previous = json.loads((HERE.parent/"results.json").read_text())
    require(overlap == previous["overlap"], "known panel history")
    start = wall()
    with offline():
        result = asyncio.run(scenarios(binary, models, panels))
    timing["sdk_ns"] = wall()-start
    result["overlap"] = overlap
    for k, row in result["baseline"].items():
        require(all(previous["groups"][k][field] == value for field, value in row.items()),
                "same no-withdrawal SDK expense")
    return result, timing


if __name__ == "__main__":
    report, timing = study(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
    fit.emit(report)
