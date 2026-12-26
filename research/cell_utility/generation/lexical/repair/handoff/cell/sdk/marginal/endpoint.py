"""Independent controller of the approved mock replicas. No training masks required."""
from collections import Counter
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall

from .......data import require
from ..... import fit
from .credit import Summary
from .protocol import (ARMS, PANELS, N, ASK, ALLOW, SEARCH, BASE, OUTER, CHECK, FINISH,
                       CLOSE, COUNTERS, COMPLETE, NO_CONSENSUS, DENIED)
from .world import inventory, library, Mock, changed


class Replica:
    def __init__(self, original, permitted):
        self.site = original.copy()
        self.permitted = permitted
        self.initial = self.site.frame()
        self.account = self.site.world.tools.db.model_dump()
        self.done = []
        self.answer = self.visible = None

    def ask(self):
        require(self.answer is None, "one diagnosis")
        self.answer = self.site.ask()
        require(self.answer.abroad and not self.answer.speed and self.initial == self.site.frame(),
                "same public service conditions")
        return bytes((fit.encode(self.answer.bits), int(self.answer.preference), int(self.permitted)))

    def apply(self, action):
        require(self.permitted and self.answer is not None and self.visible is None,
                "current authority and pending simulation")
        if action == CHECK:
            require(len(self.done) >= 2, "verify after setup")
            self.visible = self.site.available()
        else:
            require(ALLOW <= action <= OUTER and (not self.done or self.done[-1] < action),
                    "ordered mock actions only")
            if len(self.done) < 2:
                require(action == (ALLOW, SEARCH)[len(self.done)], "fixed permitted preamble")
            self.site.apply(action)
            self.done.append(action)
        require(self.initial == self.site.frame(), "protected public user state")
        account = self.site.world.tools.db.model_dump()
        if action == ALLOW:
            require(changed(self.account, account) == 1, "exact approved public service flag")
            self.account = account
        require(account == self.account, "other account fields unchanged")

    def close(self, status, counters):
        require(self.answer is not None and status in (COMPLETE, NO_CONSENSUS, DENIED),
                "one result")
        require(self.permitted == (status != DENIED) and bool(self.done) == (status == COMPLETE)
                and (self.visible is not None) == (status == COMPLETE), "approved or refused")
        stats = dict(zip(COUNTERS, counters, strict=True))
        require(stats["checks"] == int(self.visible is not None)
                and stats["writes"] == len(self.done)
                and stats["entered"] == stats["approved"] == 1+len(self.done)+stats["checks"]
                and stats["denied"] == int(status == DENIED)
                and stats["interruptions"] == stats["approved"]+stats["denied"]
                and stats["model_calls"] == stats["interruptions"]+1, "both sides count the same calls")
        self.stats = dict(**stats, tasks=1, questions=7, requests=7+len(self.done)+stats["checks"],
                          no_consensus=int(status == NO_CONSENSUS), setup=int(bool(self.done)),
                          adapted=int(OUTER in self.done), completed=int(status == COMPLETE))

    def audit(self, goal, reference, actions):
        # These labels remain in the independent simulator after the SDK has stopped.
        complete = bool(self.done)
        visible = self.site.copy().available()
        official = self.site.terminal()
        equal = self.site.state() == reference
        correct = self.done == actions
        passed = bool(self.visible) and visible and official and equal and correct
        return dict(**self.stats, passed=int(passed), reported=int(bool(self.visible)),
                    available=int(visible), official=int(official), already_available=int(goal),
                    repaired=int(passed and not goal), wrong_order=int(complete and not correct),
                    drift=int(complete and not equal), assertion_failed=int(complete and not official),
                    spent_unfinished=int(not passed)*self.stats["requests"])


def reference(original):
    """Independent, after all branches. The client never sees the oracle."""
    before = original.copy().available()
    strict = original.copy()
    view = strict.ask()
    plan = [ALLOW, SEARCH]+[BASE+i for i in fit.SUBSETS[fit.hand(view.bits)]]
    if not view.preference:
        plan.append(OUTER)
    for action in plan:
        strict.apply(action)
    visible = strict.available()
    official = strict.terminal()
    require(visible and official and not strict.world.user_tools.device.active_apn_settings.reset_at_reboot,
            "strict simulation target")
    return (before, strict.state(), plan), 6+len(plan)+1


def one(original, granted, receive, send):
    replica = Replica(original, granted)
    require(receive(1) == bytes([ASK]), "ordered request")
    send(replica.ask())
    while True:
        code = receive(1)[0]
        if code == FINISH:
            status, *counts = CLOSE.unpack(receive(CLOSE.size))
            replica.close(status, counts)
            send(b"K")
            return replica
        replica.apply(code)
        send(b"K")


def evaluate(repo, receive, send):
    t = wall()
    recipes, binder = inventory(repo)
    lib = library(repo)
    data = {k: [Mock(lib, item, binder) for item in group] for k, group in recipes.items()}
    load_ns = wall()-t
    send(b"R")
    totals = {k: Summary() for k in PANELS}
    separate = Counter()
    together = {k: Counter() for k in ARMS}
    for i in range(N):
        matched = {}
        for key in PANELS:
            original = data[key][i]
            batch = {name: one(original, name != "deny", receive, send) for name in ARMS}
            require(all(x.answer == batch["L"].answer and x.answer.preference == (key == "on")
                        for x in batch.values()), "identical initial explicit answers")
            target, cost = reference(original)
            separate.update(reference_requests=cost,
                            audit_visibility=1+len(batch), audit_goal=1+len(batch))
            matched[key] = {name: site.audit(*target) for name, site in batch.items()}
            totals[key].update(matched[key])
        for k in ARMS:
            a, b = matched["on"][k], matched["off"][k]
            together[k].update(both=a["passed"]*b["passed"], on_only=a["passed"]*(1-b["passed"]),
                               off_only=b["passed"]*(1-a["passed"]),
                               neither=(1-a["passed"])*(1-b["passed"]),
                               off_extra_requests=b["requests"]-a["requests"])
    return dict(panels={k: v.result() for k, v in totals.items()},
                preference=together, audit=separate), load_ns


def main(repo):
    def receive(n):
        result = sys.stdin.buffer.read(n)
        require(len(result) == n, "complete local message")
        return result

    def send(buffer):
        require(sys.stdout.buffer.write(buffer) == len(buffer), "whole reply")
        sys.stdout.buffer.flush()

    report, elapsed = evaluate(repo, receive, send)
    send(elapsed.to_bytes(8, "little")+json.dumps(report, separators=(",", ":"),
                                                sort_keys=True).encode("ascii"))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
