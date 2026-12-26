"""The host executes the native proposals, then audits them against the locked reference."""
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall

import numpy as np

from .....data import require
from ... import fit
from ...context import adapt
from ...context.score import first_candidate, record, tally
from ..score import extra_panel
from .bridge import reader, revoke_during, bill
from .train import HERE, prepare


class Panel:
    def __init__(self, users):
        self.users = users
        self.views = [u.copy().ask() for u in users]
        require(all(v.abroad and not v.speed and v.count == 6 for v in self.views), "MMS only")
        self.answers = [fit.encode(v.bits) for v in self.views]
        self.reference = None
        self.rows = {"joint": [], "A": [], "B": []}
        self.executed = self.writes = 0

    def controls(self):
        modes = {"hand": [], "unchanged_core": []}
        self.reference = []
        for u, v in zip(self.users, self.views):
            target = fit.hand(v.bits)
            hit, w, state = adapt.execute(u, v, target, True)
            old, prior, baseline = adapt.execute(u, v, target, False)
            self.reference.append((target, state))
            modes["hand"].append((hit, w, True))
            modes["unchanged_core"].append((old, prior, baseline == state))
        n = len(self.users)
        self.control = {}
        for k, rows in modes.items():
            tests, writes, match = map(np.asarray, zip(*rows))
            self.control[k] = record(tests, match, writes, 6*n, n)

    def consume(self, host, name, live):
        n = len(self.users)

        def dispatch(values):
            # No Python scores, goals, or human actions are provided to this call.
            executed = []
            for i, action in enumerate(values):
                if action == -1:
                    continue
                hit, w, state = adapt.execute(self.users[i], self.views[i], action, True)
                self.executed += 1
                self.writes += w
                executed.append((i, hit, w, state))
            return values, executed

        status, result = host.serve(self.answers, dispatch)
        require(status == "committed", "authorized service")
        values, executed = result
        d = fit.dictionary(np.asarray([v.bits for v in self.views], bool))
        require(np.array_equal(values, first_candidate(d, live)), "post-dispatch agreement")
        if self.reference is None:
            self.controls()
        tests, writes, match = [], [], []
        for i, hit, w, state in executed:
            action, goal = self.reference[i]
            tests.append(hit)
            writes.append(w)
            match.append(action == values[i] and goal == state)
        outcome = record(np.array(tests, bool), np.array(match, bool),
                         np.array(writes, int), 6*n, n)
        self.rows[name].append(outcome)

    def report(self):
        n = len(self.users)
        summary = {}
        for k, items in self.rows.items():
            row = tally(items, n)
            row.pop("first")
            row.update(runs=len(items), perfect=sum(r["passed"] == n for r in items),
                       complete_rejection=sum(r["accepted"] == 0 for r in items))
            summary[k] = row
        return dict(n=n, controls=self.control, models=summary,
                    native_executions=self.executed, native_writes=self.writes)


def run(binary, models, panels):
    ledger, events = [], Counter()
    probes = panels["large"]
    for r, snapshots in enumerate(models):
        a, b, joint = snapshots
        stage, other = ("prepared", "released") if r % 2 == 0 else ("released", "prepared")
        for revoke in ("A", "B", "reader"):
            one = probes.answers[r:r+1]

            def dispatch(values):
                # Even a stale batch reaching the callback would be counted here.
                events["unexpected_dispatch"] += 1
                for action in values:
                    if action >= 0:
                        adapt.execute(probes.users[r], probes.views[r], action, True)
                        events["unexpected_execution"] += 1

            with reader(binary, ledger) as host:
                require(host.serve(one, dispatch) == ("disabled", None), "fresh process")
                events["cold"] += 1
                host.allow_mock_mms(snapshots)
                if revoke == "A":
                    for panel in panels.values():
                        panel.consume(host, "joint", joint)
                else:
                    def positive(values):
                        action, = values
                        require(action >= 0, "joint approval")
                        hit, w, state = adapt.execute(probes.users[r], probes.views[r], action, True)
                        require(hit and probes.reference[r] == (action, state), "prior completion")
                        events["prior_calls"] += 7+w
                        events["prior_completed"] += 1
                    require(host.serve(one, positive) == ("committed", None), "prior delivery")
                event = revoke_during(host, one, dispatch, stage, revoke)
                events[revoke+"_"+event] += 1
                if revoke != "reader":
                    keep, sole = ("B", b) if revoke == "A" else ("A", a)
                    for panel in panels.values():
                        panel.consume(host, keep, sole)
                    event = revoke_during(host, one, dispatch, other, keep)
                    events["last_"+event] += 1
                require(host.serve(one, dispatch) == ("disabled", None), "blocked after removal")
                events["disabled_after_"+revoke] += 1
    require(not events["unexpected_dispatch"] and not events["unexpected_execution"],
            "no stale operation")
    events["unexpected_dispatch"] = events["unexpected_execution"] = 0
    return dict(events=events, transport=bill(ledger))


def study(repo, binary):
    report, timing, models = prepare(repo, binary)
    require(report == json.loads((HERE/"lock.json").read_text()), "P3 and native table replay")
    start = wall()
    old, _ = fit.sources(repo)
    recipes, overlap = extra_panel(repo, old)
    lib = adapt.extended(repo)
    panels = {k: Panel([adapt.Scenario(lib, item) for item in group]) for k, group in recipes.items()}
    timing["load_panels_ns"] = wall()-start
    start = wall()
    result = run(binary, models, panels)
    timing["native_and_simulation_ns"] = wall()-start
    prior = json.loads((HERE.parent/"sync"/"stop"/"results.json").read_text())
    require(overlap == prior["overlap"], "same panel history")
    result.update(overlap=overlap, panels={k: p.report() for k, p in panels.items()})
    for k, panel in result["panels"].items():
        baseline = prior["panels"][k]
        require(baseline["controls"] == panel["controls"], "unchanged controls")
        joint = panel["models"]["joint"]
        require(all(joint[s] == v for s, v in baseline["models"]["P3"].items()), "same P3 result")
    return result, timing


if __name__ == "__main__":
    result, timing = study(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
    fit.emit(result)
