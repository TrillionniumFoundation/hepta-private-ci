"""Before each assistant message decide whether to request any order reads, and which."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction as F

from prefix import task_root
from ..student_batches import selector as batch

check, host = batch.check, batch.host


@dataclass(frozen=True)
class Context:
    observed: batch.Observation
    event: str
    previous_action: str
    new_user: bool

    def state(self, coarse):
        return ".".join((coarse, self.event, self.previous_action, str(int(self.new_user))))


@dataclass(frozen=True)
class Turn:
    task: str
    context: Context
    target: frozenset


def category(names):
    if not names:
        return "speech"
    if len(names) > 1:
        return "mixed"
    if batch.READ in names:
        return "order"
    if batch.PROFILE in names:
        return "profile"
    if names & host.CHANGE:
        return "change"
    return "other"


def prefix(ep):
    history = batch.History()
    event, action, new_user = "begin", "begin", False
    for m in ep["messages"]:
        if m["role"] == "assistant":
            # Freeze all features before reading any field of this assistant turn.
            context = Context(history.snapshot(), event, action, new_user)
            calls = m.get("tool_calls") or ()
            target = frozenset(c["arguments"]["order_id"] for c in calls if c["name"] == batch.READ)
            yield Turn(task_root("retail", ep["task_id"]), context, target)
            names = {c["name"] for c in calls}
            action = category(names)
            for c in calls:
                history.actions[c["id"]] = c["name"]
            if batch.READ in names:
                new_user = False
        elif m["role"] == "user":
            history.text.append((m.get("content") or "").lower())
            new_user = True
        elif m["role"] == "tool":
            history.returned(m)
        event = m["role"]


def cases(episodes, selected, training):
    data = []
    for ep in episodes:
        if task_root("retail", ep["task_id"]) not in selected:
            continue
        if training and ep["reward_info"]["reward"] != 1:
            continue
        data.extend(prefix(ep))
    return data


def errors(chosen, target):
    good = int(bool(target) and chosen == target)
    extra = len(chosen - target)
    return good-extra, int(chosen == target), -len(chosen)


def tally(turns, owners):
    weights = batch.weights(turns, owners)
    table = defaultdict(lambda: defaultdict(lambda: [F(0), F(0), F(0)]))
    for row in turns:
        code, opts = batch.options(row.context.observed)
        fine = row.context.state(code)
        weight = weights[row.task]
        for name, choice in opts.items():
            impact = errors(choice, row.target)
            for state in (fine, code):
                record = table[state][name]
                for j in range(3):
                    if impact[j]:
                        record[j] += weight * impact[j]
    return {k: dict(v) for k, v in table.items()}


def fit(tables, mask=7, allow_position=True, accuracy=False):
    sources = [tables[k] for i, k in enumerate(host.SOURCES) if mask & (1 << i)]
    check(sources)
    pool = batch.RULES if allow_position else batch.SET
    result = {}
    j = int(accuracy)
    for state in sorted({k for table in sources for k in table}):
        active = [t[state] for t in sources if state in t]
        def compare(k):
            return sum(t[k][j] for t in active), sum(t[k][2] for t in active)
        result[state] = max(pool, key=compare)
    return result


def decide(context, model, simple=False):
    coarse, choices = batch.options(context.observed)
    key = coarse if simple else context.state(coarse)
    name = model.get(key, model.get(coarse, "none"))
    result = choices[name]
    check(result <= set(context.observed.roster))
    return result


def collision(turns):
    targets = defaultdict(Counter)
    authorized = defaultdict(Counter)
    for row in turns:
        obs = row.context.observed
        state = row.context.state(batch.options(obs)[0])
        targets[state][bool(row.target)] += 1
        if obs.scope == "known":
            authorized[state][bool(row.target)] += 1
    def describe(by_state):
        cells = [v for v in by_state.values() if v[True] and v[False]]
        return dict(states=len(by_state), mixed=len(cells), turns=sum(sum(v.values()) for v in cells),
                    unavoidable_if_one_binary_decision=sum(min(v.values()) for v in cells))
    return dict(all=describe(targets), known=describe(authorized))


def inventory(turns):
    known = [row for row in turns if row.context.observed.scope == "known"]
    matched = [row for row in turns if row.target]
    return dict(total=len(turns), known=len(known), target=len(matched),
                target_known=sum(bool(row.target) for row in known),
                requested=sum(len(row.target) for row in matched),
                unavailable=sum(not row.target <= set(row.context.observed.roster) for row in matched),
                conflict=collision(turns))
