"""Select a set of orders using a completed prefix only. No real tool calls."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
import re

from prefix import task_root
from ..student_origins import train as source

check, host = source.check, source.host
READ, PROFILE = "get_order_details", "get_user_details"
SET = ("none", "roster", "unread", "mentioned", "new_mentions", "prefer_all")
RULES = (*SET, "first", "first_unread", "last_mention", "prefer_first")


@dataclass(frozen=True)
class Observation:
    roster: tuple
    past: frozenset
    references: tuple
    scope: str


@dataclass(frozen=True)
class Batch:
    task: str
    context: Observation
    labels: tuple
    accompanying: str


class History:
    def __init__(self):
        self.text = []
        self.owners = set()
        self.rosters = set()
        self.reads = set()
        self.actions = {}

    def returned(self, message):
        if message["error"]:
            return
        name = self.actions.get(message["id"])
        if name not in (READ, PROFILE):
            return
        obj = source.v.parse_tool(message.get("content"))
        if not isinstance(obj, dict) or type(obj.get("user_id")) is not str:
            return
        self.owners.add(obj["user_id"])
        if name == READ:
            if type(obj.get("order_id")) is str:
                self.reads.add(obj["order_id"])
        else:
            orders = obj.get("orders")
            if isinstance(orders, list) and all(type(o) is str and o for o in orders):
                self.rosters.add(tuple(orders))

    def snapshot(self):
        if len(self.owners) > 1 or len(self.rosters) > 1:
            return Observation((), frozenset(), (), "conflict")
        if len(self.owners) != 1 or not self.rosters:
            return Observation((), frozenset(), (), "missing")
        roster = next(iter(self.rosters))
        if len(set(roster)) != len(roster) or not self.reads <= set(roster):
            return Observation((), frozenset(), (), "conflict")
        positions = []
        for order in roster:
            pattern = re.compile(r"(?<![a-z0-9])"+re.escape(order.lstrip("#").lower())+r"(?![a-z0-9])")
            for j, line in enumerate(self.text):
                positions.extend((j, m.start(), order) for m in pattern.finditer(line))
        references = tuple(o for _, _, o in sorted(positions))
        return Observation(roster, frozenset(self.reads), references, "known")


def project(ep):
    h = History()
    for m in ep["messages"]:
        if m["role"] == "user":
            h.text.append((m.get("content") or "").lower())
        elif m["role"] == "tool":
            h.returned(m)
        elif m["role"] == "assistant":
            calls = m.get("tool_calls") or ()
            if any(c["name"] == READ for c in calls):
                obs = h.snapshot()
                labels = tuple(c["arguments"]["order_id"] for c in calls if c["name"] == READ)
                check(all(type(o) is str for o in labels))
                other = {c["name"] for c in calls if c["name"] != READ}
                mix = "only_read" if not other else ("with_change" if other & host.CHANGE else "with_other")
                yield Batch(task_root("retail", ep["task_id"]), obs, labels, mix)
            for c in calls:
                h.actions[c["id"]] = c["name"]


def panel(episodes, owners, fit):
    batches = []
    for ep in episodes:
        if task_root("retail", ep["task_id"]) not in owners:
            continue
        if fit and ep["reward_info"]["reward"] != 1:
            continue
        batches.extend(project(ep))
    return batches


def options(obs, reverse=False):
    roster = obs.roster[::-1] if reverse else obs.roster
    allowed = frozenset(roster)
    remaining = tuple(k for k in roster if k not in obs.past)
    unread = frozenset(remaining)
    mentioned = frozenset(obs.references)
    fresh = mentioned & unread
    first = frozenset(remaining[:1])
    choices = dict(none=frozenset(), roster=allowed, unread=unread, mentioned=mentioned,
                   new_mentions=fresh, prefer_all=fresh or unread, first=frozenset(roster[:1]),
                   first_unread=first, last_mention=frozenset(obs.references[-1:]),
                   prefer_first=fresh or first)
    check(tuple(choices) == RULES and all(x <= allowed for x in choices.values()))
    check(obs.scope == "known" or not allowed)
    state = "".join(str(int(x)) for x in (len(roster) >= 2, bool(obs.past), bool(fresh), bool(unread)))
    return state, choices


def weights(data, owners):
    task_counts = Counter(row.task for row in data)
    tasks_by_user = Counter(owners[k] for k in task_counts)
    weight = {t: F(1, n * len(tasks_by_user) * tasks_by_user[owners[t]]) for t, n in task_counts.items()}
    check(sum(weight[x.task] for x in data) == 1)
    return weight


def tally(data, owners):
    table = defaultdict(lambda: defaultdict(lambda: [F(0), F(0), F(0)]))
    by_task = weights(data, owners)
    for row in data:
        state, candidates = options(row.context)
        actual = frozenset(row.labels)
        for key, prediction in candidates.items():
            for group in ("all", state):
                dest = table[group][key]
                dest[0] += int(prediction == actual) * by_task[row.task]
                dest[1] -= len(prediction - actual) * by_task[row.task]
                dest[2] -= len(prediction) * by_task[row.task]
    return {k: dict(choices) for k, choices in table.items()}


def fit(tables, mask, use_position):
    choose = RULES if use_position else SET
    selected = [tables[k] for i, k in enumerate(host.SOURCES) if mask & (1 << i)]
    check(selected)
    result = {}
    for group in sorted({g for table in selected for g in table}):
        def objective(rule):
            return tuple(sum(t[group][rule][i] for t in selected if group in t) for i in range(3))
        result[group] = max(choose, key=objective)
    return result


def decide(obs, policy, reverse=False, coarse=False):
    state, choices = options(obs, reverse)
    key = policy["all"] if coarse else policy.get(state, policy["all"])
    return choices[key]


def structure(data):
    """Upper bounds apply per call. Set targets and ordering are tabulated separately."""
    counts, scope, mix, histogram = Counter(), Counter(), Counter(), Counter()
    for row in data:
        targets = Counter(row.labels)
        ordered = tuple(o for o in row.context.roster if o in targets)
        n = len(row.labels)
        scope[row.context.scope] += 1
        mix[row.accompanying] += 1
        histogram[n] += 1
        counts["messages"] += 1
        counts["calls"] += n
        counts["single_upper"] += max(targets.values())
        counts["scoped_single_upper"] += max((targets[o] for o in ordered), default=0)
        counts["duplicate_calls"] += n - len(targets)
        counts["outside_or_missing"] += int(len(ordered) != len(targets))
        if n > 1:
            counts["parallel"] += 1
            counts["parallel_only_read"] += int(row.accompanying == "only_read")
            counts["parallel_in_order"] += int(row.labels == ordered)
            counts["parallel_in_scope"] += int(len(ordered) == len(targets))
        # With additional information, compare slot j to the j-th unread roster entry.
        # Neither index nor the call count enters the learned set decisions above.
        rest = tuple(o for o in row.context.roster if o not in row.context.past)[:n]
        counts["indexed_hits"] += sum(u == v for u, v in zip(rest, row.labels))
        counts["indexed_sequence"] += int(rest == row.labels)
        counts["indexed_set"] += int(set(rest) == set(row.labels))
        counts["reachable"] += int(frozenset(row.labels) in options(row.context)[1].values())
    return dict(counts, scope=dict(scope), mixed=dict(mix), sizes=dict(histogram))
