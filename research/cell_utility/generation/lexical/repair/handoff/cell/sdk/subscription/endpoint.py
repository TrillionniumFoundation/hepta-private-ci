"""An independent simulator. This process has no learned mask, certificate or price."""
import json
from pathlib import Path
import sys
from time import perf_counter_ns as wall
from collections import Counter

from prefix import task_root
from .......data import require
from ..... import fit, simulator as sim
from .....context import adapt
from ..marginal.world import Recipe, Mock, library, LOCATION
from ..marginal.endpoint import Replica, reference
from ..marginal.protocol import (PANELS, ASK, ALLOW, SEARCH, BASE, OUTER, CHECK, FINISH, CLOSE)
from .policy import ARMS, N


def inventory(repo):
    old, _ = fit.sources(repo)
    used, _ = sim.inventory(repo, old)
    small = {adapt.signature(t.initial) for t in used["train"]}
    high = {adapt.signature(t.initial) for k in ("four", "many") for t in used[k]}
    records = json.loads(sim.blob(repo, "tasks.json"))
    targets = {json.dumps(a["arguments"], sort_keys=True) for t in records
               if [q["func_name"] for q in (t["evaluation_criteria"]["env_assertions"] or [])] == [sim.GOAL]
               for a in t["initial_state"]["initialization_actions"]
               if a["func_name"] == "enable_roaming" and a["env_type"] == "assistant"}
    target, = targets
    binder = json.loads(target)
    groups = {k: {} for k in PANELS}
    previous = set()
    for t in records:
        if task_root("telecom", t["id"]) in old:
            continue
        st, reward = t["initial_state"], t["evaluation_criteria"]
        if (reward["reward_basis"] != ["ENV_ASSERTION"] or st["initialization_data"]
                or st["message_history"]):
            continue
        tests = reward["env_assertions"] or []
        if [q["func_name"] for q in tests] != [sim.GOAL]:
            continue
        calls = st["initialization_actions"]
        if [a["func_name"] for a in calls if a["env_type"] == "assistant"] != ["disable_roaming"]:
            continue
        initial = tuple((a["func_name"], a["arguments"]) for a in calls)
        names = {k for k, _ in initial}
        require(initial[-1][0] == "simulate_network_search" and names <= sim.INIT | LOCATION
                and all(args == binder for k, args in initial if k == "disable_roaming"),
                "same mock target and final initialization refresh")
        base = adapt.signature([(k, v) for k, v in initial if k in sim.INIT])
        if len(base) >= 4:
            previous.add(base)
            continue
        key = "on" if "turn_roaming_on" in names else "off"
        q, = tests
        require(1 <= len(base) <= 3 and base not in groups[key] and q["env_type"] == "user"
                and q["arguments"] == {"expected_status": True} and q["assert_value"] is True,
                "small, paired positive goal")
        groups[key][base] = Recipe(initial, (q["func_name"], q["arguments"], q["assert_value"]))
    shared = [k for k in groups["on"] if k in groups["off"]]
    require(len(shared) == N and len(small.intersection(shared)) == 76 and
            not (high | previous).intersection(shared), "disjoint teaching and previous scoring")
    return {k: [v[sig] for sig in shared] for k, v in groups.items()}, binder


class Short(Replica):
    def apply(self, slot):
        if slot == ALLOW:
            require(not self.done, "first approved step")
            return super().apply(slot)
        require(self.permitted and self.answer is not None and self.visible is None
                and self.done and self.done[0] == ALLOW, "same service authority")
        if slot == CHECK:
            self.visible = self.site.available()
        else:
            require(BASE <= slot <= OUTER and self.done[-1] < slot, "strict suffix")
            self.site.apply(slot)
            self.done.append(slot)
        require(self.initial == self.site.frame() and self.account == self.site.world.tools.db.model_dump(),
                "same protected fields")


def one(original, arm, receive, send):
    cls = Replica if arm.startswith("old_") else Short
    replica = cls(original, arm != "deny")
    require(receive(1) == bytes([ASK]), "new approved local diagnosis")
    send(replica.ask())
    while True:
        op = receive(1)[0]
        if op == FINISH:
            status, *counts = CLOSE.unpack(receive(CLOSE.size))
            replica.close(status, counts)
            send(b"K")
            return replica
        replica.apply(op)
        send(b"K")


def compare(x, y):
    both = x["passed"]*y["passed"]
    return dict(both=both, only_left=x["passed"]-both, only_right=y["passed"]-both,
                neither=1-x["passed"]-y["passed"]+both,
                delta=x["requests"]-y["requests"],
                both_delta=both*(x["requests"]-y["requests"]))


def evaluate(repo, receive, send):
    start = wall()
    recipes, binder = inventory(repo)
    lib = library(repo)
    cases = {k: [Mock(lib, item, binder) for item in group] for k, group in recipes.items()}
    stamp = wall()
    send(b"R")
    audit_ns = 0
    checks = Counter()
    totals = {k: {name: Counter() for name in ARMS} for k in PANELS}
    pairs = {k: {name: Counter() for name in ARMS if name not in ("deny", "choose")} for k in PANELS}
    for i in range(N):
        for panel in PANELS:
            original = cases[panel][i]
            batch = {key: one(original, key, receive, send) for key in ARMS}
            tick = wall()
            require(all(obj.answer == batch["L"].answer and obj.answer.preference == (panel == "on")
                        for obj in batch.values()), "matched initial replies")
            # No reference is consulted until all arms for this slot have finished.
            replica = original.copy()
            replica.ask()
            replica.apply(ALLOW)
            before = replica.copy()
            replica.apply(SEARCH)
            unchanged = before.state() == replica.state()
            (already, state, plan), cost = reference(original)
            require(plan[:2] == [ALLOW, SEARCH], "old canonical plan")
            checks.update(cases=1, refresh_changed=int(not unchanged), strict_requests=cost,
                          refresh_probe_requests=8, additional_inquiries=1+len(ARMS),
                          terminal_checks=1+len(ARMS))
            scores = {}
            for key, obj in batch.items():
                steps = plan if key.startswith("old_") else [ALLOW]+plan[2:]
                x = obj.audit(already, state, steps)
                if not unchanged and not key.startswith("old_"):
                    x.update(passed=0, repaired=0, spent_unfinished=x["requests"])
                totals[panel][key].update(x)
                scores[key] = x
            for key, values in pairs[panel].items():
                values.update(compare(scores["choose"], scores[key]))
            audit_ns += wall()-tick
    return dict(totals=totals, pairs=pairs, checks=checks), (stamp-start, audit_ns)


def main(repo):
    def read(n):
        raw = sys.stdin.buffer.read(n)
        require(len(raw) == n, "complete request")
        return raw

    def send(raw):
        require(sys.stdout.buffer.write(raw) == len(raw), "complete reply")
        sys.stdout.buffer.flush()

    report, times = evaluate(repo, read, send)
    send(b"".join(t.to_bytes(8, "little") for t in times)+
         json.dumps(report, separators=(",", ":"), sort_keys=True).encode("ascii"))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
