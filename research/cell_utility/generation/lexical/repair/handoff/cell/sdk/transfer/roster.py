"""Roster only. No target action sets are read by this module."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import task_root
from .......data import require
from ..... import simulator
from .....context import adapt
from .... import score as handoff
from ..marginal import world
from ..observation import fixture
from ..subscription import endpoint as subscription

HERE = Path(__file__).resolve().parent
SKIP = frozenset(("set_user_info", "set_user_location", "turn_roaming_on", "turn_roaming_off",
                  "simulate_network_search", "enable_roaming", "disable_roaming"))
ACCOUNT = SKIP | {"set_data_usage", "suspend_line_for_overdue_bill"}
FILTERS = (frozenset(), SKIP, ACCOUNT)
N = 70


def initial(item):
    return tuple((a["func_name"], a["arguments"]) for a in item["initial_state"]["initialization_actions"])


def signature(actions, drop):
    return tuple(sorted((k, json.dumps(v, sort_keys=True)) for k, v in actions if k not in drop))


def gather(repo):
    roster = json.loads(fixture.extra(repo, "split_tasks.json"))
    base = set(roster["base"])
    old = {task_root("telecom", i) for i in base}
    roots = simulator.inventory(repo, old)[0]
    extended = adapt.panels(repo, old)[0]
    former = [
        roots["train"], roots["four"], roots["many"], extended["home_speed"], extended["away_speed"],
        *handoff.extra_panel(repo, old)[0].values(), *world.inventory(repo)[0].values(),
        *subscription.inventory(repo)[0].values()]
    require(list(map(len, former)) == [82, 69, 92, 11, 12, 160, 82, 162, 162, 79, 79], "prior coverage")
    all_rows = json.loads(simulator.blob(repo, "tasks.json"))
    known = [initial(t) for t in all_rows if t["id"] in base]
    candidates = [t for t in all_rows if t["id"] not in base]
    require(len(known) == 114 and len(candidates) == 2171, "official base")
    known.extend(t.initial for group in former for t in group)
    trace = []
    for drop in FILTERS:
        excluded = {signature(row, drop) for row in known}
        candidates = [t for t in candidates if signature(initial(t), drop) not in excluded]
        trace.append(len(candidates))
    require(trace == [1172, 1005, N], "strict structural exclusions")
    groups = [signature(initial(t), ACCOUNT) for t in candidates]
    full = [signature(initial(t), frozenset()) for t in candidates]
    require(len(set(full)) == N and len(set(groups)) == 10, "distinct initializations")
    reason = sorted({fixture.reason(t) for t in all_rows if t["id"] in set(roster["train"])})
    kinds = [reason.index(fixture.reason(t))+1 for t in candidates]
    require(Counter(kinds) == {2: 64, 3: 6}, "old reason support")
    require(all(not t["initial_state"]["initialization_data"] and not t["initial_state"]["message_history"]
                and all(a["func_name"] in fixture.INITIAL[a["env_type"]]
                        for a in t["initial_state"]["initialization_actions"]) for t in candidates),
            "supported official simulation")
    totals = dict(all=len(all_rows), base=len(base), former=list(map(len, former)), remaining=trace,
                  unique_initial=len(set(full)), groups=len(set(groups)),
                  size_histogram=Counter(Counter(groups).values()),
                  reason_sizes=sorted(Counter(kinds).values()),
                  receipt=sha256(json.dumps(full, separators=(",", ":")).encode("utf-8")).hexdigest())
    # JSON comparison uses exactly the same key types as the public file.
    return candidates, groups, json.loads(json.dumps(totals))


if __name__ == "__main__":
    print(json.dumps(gather(Path(sys.argv[1]))[2], indent=2, sort_keys=True))
