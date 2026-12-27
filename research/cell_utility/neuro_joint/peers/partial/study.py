"""Run all preregistered conditions. Only aggregates leave the scheduler."""
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np

from ..runtime.study import compare as verify_legacy
from ..runtime.study import error
from ..runtime.worker import N, PERIOD, check
from .schedule import Policy, execute, hang_test
from .verify import compare, contrast


def schedules():
    yield "off", Policy("off"), "off"
    yield "blackout", Policy("blackout"), "off"
    yield "clean", Policy("edge"), "off"
    yield "group", Policy("group", True), "off"
    yield "edge", Policy("edge", True), "group"
    for phase in range(7):
        for faults, control in ((False, "clean"), (True, "edge")):
            yield f"pair_{control}_{phase}", Policy("pair", faults, phase), control


def experiment(tasks):
    published = json.loads((Path(__file__).parents[1] / "runtime/results.json").read_bytes())
    arms, stored = {}, {}
    for name, policy, control in schedules():
        start = perf_counter()
        trial = execute(tasks, policy)
        report = compare(tasks, policy, trial)
        _, scores, _, masks, _, _ = trial
        if name in ("off", "clean", "group", "edge"):
            stored[name] = scores
        if name in ("clean", "group"):
            info, scores, decisions, _, links, uploaded = trial
            as_old = dict(info, operations=info["traffic"])
            equivalent = verify_legacy(tasks, (as_old, scores, decisions, masks != 0, links, uploaded),
                                       policy.faults)
            prior = published["faults" if policy.faults else "clean"]
            check(prior["operations"] == info["traffic"], "legacy frame drift")
            report["max_error"] = max(report["max_error"], *equivalent["max_error"].values(),
                                      *(error(equivalent["sources"][s]["linked"]["brier"],
                                              prior["sources"][s]["linked"]["brier"])
                                        for s in ("o4", "gpt")))
        if name == "edge":
            check(report["exchange_bytes"] == arms["group"]["exchange_bytes"] and
                  report["schedule"] == arms["group"]["schedule"], "fault calendar mismatch")
        if policy.mode == "pair":
            check(report["schedule"]["requested"] == 2 * N * ((len(tasks) - 1) // PERIOD),
                  "unbudgeted relay")
        report["max_error"] = max(report["max_error"], error(scores[:, :, 1], stored["off"][:, :, 3]))
        report["versus"] = control
        report["sources"] = contrast(scores, stored[control])
        report["passes_both"] = all(s["passes"] for s in report["sources"].values())
        arms[name] = report
        print(f"{name} {perf_counter() - start:.3f}s", file=sys.stderr)
    return dict(tasks=len(tasks), rows=sum(len(x) for batch in tasks for x, _ in batch), arms=arms)


def synthetic_hang():
    rnd = np.random.default_rng(6431)
    tasks = [[(rnd.integers(0, 3, (i + 1, 12)) / 2, rnd.integers(0, 2, i + 1))
              for i in range(N)] for _ in range(18)]
    return hang_test(tasks)


def run(chain, hepta, compiler, train, target, binaries):
    from ..study import fit, stream
    start = perf_counter()
    maps, heads, _ = fit(chain, hepta, compiler, train, binaries)
    roster, o4 = stream(target, "o4", binaries, maps, heads)
    other, gpt = stream(target, "gpt", binaries, maps, heads)
    check(roster == other and len(roster) == 114, "roster")
    tasks = [a + b for a, b in zip(o4, gpt, strict=True)]
    print(f"prepare {perf_counter() - start:.3f}s", file=sys.stderr)
    return experiment(tasks)


if __name__ == "__main__":
    result = synthetic_hang() if sys.argv[1:] == ["--stall"] else run(*map(Path, sys.argv[1:]))
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
