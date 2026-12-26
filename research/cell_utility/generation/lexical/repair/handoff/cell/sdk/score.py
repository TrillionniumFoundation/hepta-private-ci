"""Real Runner interruptions around each offline public simulation function."""
import asyncio
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall

from host.native_cell.exercise import offline
from ......data import require
from .... import fit
from ....context import adapt
from ...learn import decision
from ...score import extra_panel
from ..bridge import reader, bill
from ..train import HERE, prepare
from .adapter import EXTRA, trial


class Site:
    """Only the pinned user mock is mutable. This object has no access to external tools."""
    def __init__(self, original):
        self.user = original.copy()
        self.before = adapt.frame(self.user)

    def ask(self):
        view = self.user.ask()
        require(view.abroad and not view.speed and adapt.frame(self.user) == self.before, "local MMS")
        return view

    def change(self, slot):
        if slot == EXTRA:
            self.user._call(adapt.MORE[0])
        else:
            require(0 <= slot < 9, "approved local operation")
            self.user.request(slot)
        require(adapt.frame(self.user) == self.before, "protected fields unchanged")

    def verify(self):
        self.user.available()
        require(adapt.frame(self.user) == self.before, "post-service condition")

    def audit(self, original, session):
        expected = fit.hand(session.view.bits)
        passed, writes, final = adapt.execute(original, session.view, expected, True)
        return (passed and self.user.terminal() and expected == session.action
                and self.user.world.user_tools.db == final and writes == session.stats["writes"]
                and not self.user.world.user_tools.device.active_apn_settings.reset_at_reboot)


async def services(binary, snapshots, panels):
    ledger, output, multi = [], {}, []
    for key in ("large", "small", "retained_B"):
        retained = key == "retained_B"
        users = panels["large" if retained else key]
        live = snapshots[1] if retained else snapshots[2]
        totals = Counter()
        with reader(binary, ledger) as host:
            host.allow_mock_mms(snapshots)
            if retained:
                host.withdraw("A")
            for u in users:
                site = Site(u)
                session = await trial(host, site, "full")
                stats = session.stats
                # Reference and consensus are checked only after the SDK reaches its terminal.
                predicted = decision(live, session.view.bits)
                if session.status == "uncertain":
                    require(predicted < 0 and stats["questions"] == 6 and stats["writes"] == 0
                            and stats["checks"] == 0 and stats["interruptions"] == 1,
                            "stop at diagnosis on disagreement")
                else:
                    require(session.status == "completed" and predicted == session.action,
                            "complete dispatch")
                    stats["passed"] += int(site.audit(u, session))
                    if key == "large" and stats["writes"] >= 2:
                        multi.append(u)
                totals.update(stats)
        output[key] = dict(totals)
    require(len(multi) >= 8, "enough multi-step examples")
    for policy in ("deny_ask", "deny_first", "expired", "after_one"):
        totals = Counter()
        for user in multi[:8]:
            site = Site(user)
            with reader(binary, ledger) as host:
                host.allow_mock_mms(snapshots)
                session = await trial(host, site, policy)
                stats = session.stats
                require(stats["questions"] == (0 if policy == "deny_ask" else 6)
                        and stats["writes"] == int(policy == "after_one")
                        and stats["checks"] == 0
                        and stats["blocked"] == int(policy == "expired")
                        and session.status == ("stale" if policy == "expired" else "rejected"),
                        "no effect after withdrawal or denial")
                totals.update(stats)
        output[policy] = dict(totals)
    for row in output.values():
        for field in ("questions", "checks", "writes", "outer", "completed", "passed", "uncertain",
                      "withdrawals", "blocked", "denied", "approved", "entered"):
            row.setdefault(field, 0)
        row["calls"] = row["questions"]+row["writes"]+row["checks"]
    return dict(groups=output, pipe=bill(ledger))


def study(repo, binary):
    report, times, models = prepare(repo, binary)
    require(report == json.loads((HERE/"lock.json").read_text()), "same P3 evidence")
    start = wall()
    old, _ = fit.sources(repo)
    recipes, overlap = extra_panel(repo, old)
    lib = adapt.extended(repo)
    panels = {k: [adapt.Scenario(lib, r) for r in group] for k, group in recipes.items()}
    previous = json.loads((HERE/"results.json").read_text())
    require(overlap == previous["overlap"], "disclosed panels")
    times["panels_ns"] = wall()-start
    start = wall()
    with offline():
        output = asyncio.run(services(binary, models[0], panels))
    times["offline_sdk_and_checks_ns"] = wall()-start
    output["overlap"] = overlap
    for group in ("large", "small"):
        prior = previous["panels"][group]["models"]["joint"]
        row = output["groups"][group]
        require(all(row[k] == prior[k]["mean"] for k in ("passed", "writes", "calls")),
                "same offline result")
    return output, times


if __name__ == "__main__":
    report, timing = study(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(timing, indent=2, sort_keys=True), file=sys.stderr)
    fit.emit(report)
