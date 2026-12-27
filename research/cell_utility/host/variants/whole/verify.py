"""Independent audit of every first choice, inventory, wait, proposal and bill."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from stream_owner import require
from ..access import REVIEW
from ..contract import ALTER, CHANGES, CHEAP, FILES, HASHES, INTENT, PINS
from .approval import Waiting
from ..follow.verify import proposed, windows
from ..review import actions, book, digest, trained

RECIPES = [f"{k}{limit}{delay}" for delay in range(2)
           for limit in (1, 2) for k in "RFUSP"]
NAMES = ["J", "G", "C", "N", "H", "B"]+RECIPES
rank = trained({}, None)


def index(record, cut, n):
    if not n:
        return -1
    terms = {word for m in record[:cut] if m["role"] == "user"
             for word in re.findall("[a-z0-9]+", (m.get("content") or "").lower())}
    return (4 if n == 1 else 0) | (0 if terms.isdisjoint(CHEAP) else 2) | int(not terms.isdisjoint(INTENT))


def answer(kind, rows, options):
    if kind in "RF":
        both = proposed("R", rows, options, rank)
        return both["RF".index(kind)]
    old = [i for i, pair in enumerate(rows) if max(pair[1][2:4]) == 1]
    possible = []
    for i, variants in options:
        if i not in old or len(variants) == 0:
            continue
        x = rows[i][1]
        if kind == "U":
            numbered = [j for j, v in enumerate(variants) if v[9] == 1]
            if len(numbered) >= 2:
                return []
            possible.extend([i, j] for j in numbered)
            continue
        if kind == "P":
            if len(old) != 1:
                return []
            if x[8] == 1:
                runner = [j for j, v in enumerate(variants) if v[6] == 1]
                if len(runner) == 1 and variants[runner[0]][7] == 1:
                    return [[i, runner.pop()]]
                return []
        scored = [(rank("R", 1, v), j) for j, v in enumerate(variants)]
        scored.sort(reverse=True)
        top, j = scored[0]
        if len(scored) > 1 and scored[1][0] == top:
            continue
        v = variants[j]
        if x[7] and (v[9] or (min(v[3:5]) > 0 and v[10] == 0)):
            possible.append([i, j])
    return possible


def receipt(ok, bad, y, valid, can, present, orders, items, waits, missed):
    return {k: int(v) for k, v in dict(full=ok, wrong=bad, positive=bool(y), valid=valid,
            reachable=can, eligible=present, orders=orders, products=items, waits=waits,
            missed=missed, cents=100*ok-100*bad-sum((orders, items, waits, missed*2))).items()}


def display(messages, db, who, consent, calls=None):
    stream = windows(messages, db, who, consent)
    start = next(stream)
    cut, n, rows, _, choices, maps = start
    cell = index(messages, cut, n)
    if calls is None:
        replies = {v["id"] for v in messages[cut:] if v["role"] == "tool" and not v["error"]}
        calls = [c for row in messages[cut:] if row["role"] == "assistant"
                 for c in row.get("tool_calls") or [] if c["id"] in replies]
    goals = actions(calls)
    good = all(db["orders"][v["arguments"]["order_id"]]["status"] == ALTER[v["name"]]
               for v in calls if v["name"] in ALTER)
    base = [["N", [], [], []], receipt(0, 0, goals, good, 0, 0, 0, 0, 0, 0)]
    menu = {"N": base}
    if cell == -1:
        menu.update(dict.fromkeys(RECIPES, base))
        return cell, menu
    priority = sorted(range(len(rows)), key=lambda i: -rank("R", 0, rows[i][1]))
    order = list(dict.fromkeys(rows[i][0] for i in priority))
    later = None
    if any(choices[i] for i, (p, _) in enumerate(rows) if p in order[:2]):
        later = next(stream, None)
    for count in (1, 2):
        slots = order[:count]
        indices = [i for j in slots for i, row in enumerate(rows) if row[0] == j]
        possible = any(choices[i] for i in indices)
        untouched = set(indices)
        for goal in goals:
            match = next((j for j in untouched if goal in maps[j]), None)
            if match is None:
                break
            untouched.remove(match)
        reachable = bool(goals) and good and len(indices)-len(untouched) == len(goals)
        for delay in (0, 1):
            wait = int(possible and delay)
            chain = [start]+([later] if wait else [])
            marks = []
            endpoint = None
            for view in chain:
                endpoint = None if view is None else [view[2], [[i, view[4][i]] for i in indices]]
                marks.append(digest(endpoint))
            miss = int(endpoint is None)
            for kind in "RFUSP":
                key = f"{kind}{count}{delay}"
                selected = [] if miss else answer(kind, *endpoint)
                final = [maps[i][j] for i, j in selected]
                correct = good and bool(final) and sorted(final) == sorted(goals)
                wrong = bool(final) and not correct
                totals = receipt(correct, wrong, goals, good, reachable, possible, n, len(slots), wait, miss)
                menu[key] = [[key, slots, marks, selected], totals]
    return cell, menu


def samples(cases, archives, db, consent):
    for owner, key, _ in cases:
        for source in "CG":
            consent()
            demos = [ep for ep in archives[source][key] if ep["reward_info"]["reward"] == 1]
            for episode in demos:
                cell, menu = display(episode["messages"], db, owner, consent)
                if cell != -1:
                    scores = [menu[recipe][1]["cents"] for recipe in RECIPES]
                    yield owner, source, cell, [v*12//len(demos) for v in scores]


def recover(records, held):
    table = {label: [[0 for r in RECIPES] for _ in range(8)] for label in "GC"}
    for account, label, cell, values in records:
        if account != held:
            table[label][cell] = list(map(sum, zip(table[label][cell], values, strict=True)))
    return table


def quote(policy, cell, report):
    if cell == -1:
        return "N"
    if policy == "H":
        return "N" if cell in (4, 0) else "P20"
    if policy in RECIPES or policy == "N":
        return policy
    columns = [row for key, bank in report.items() if key == policy or policy in ("B", "J")
               for i, row in enumerate(bank) if i == cell or policy == "B"]
    values = [0]+list(map(sum, zip(*columns, strict=True)))
    return (["N"]+RECIPES)[max(range(len(values)), key=values.__getitem__)]


def verify(root, path, grants, trace):
    checker = Waiting(path)
    try:
        consent = lambda: checker.check_wait(grants, REVIEW)
        consent()
        db = book(root/"data/tau2/domains/retail/db.json", HASHES["data/tau2/domains/retail/db.json"])
        archives = {}
        for group in "GCO":
            consent()
            filename = FILES[group]
            data = book(root/"data/tau2/results/final"/filename, PINS[filename])
            archives[group] = defaultdict(list)
            for ep in data["simulations"]:
                archives[group][ep["task_id"]].append(ep)
        cases = []
        for task in data["tasks"]:
            calls = task["evaluation_criteria"]["actions"] or []
            owners = {db["orders"][c["arguments"]["order_id"]]["user_id"]
                      for c in calls if c["name"] in CHANGES}
            if owners:
                require(len(owners) == 1, "owner")
                cases.append((owners.pop(), task["id"], calls))
        cases.sort(key=lambda case: sha256(("cell-v1/retail/"+str(case[1])).encode()).hexdigest())
        records = list(samples(cases, archives, db, consent))
        owners = list(dict.fromkeys(row[0] for row in cases))
        require(len(cases) == 102 and len(trace) == len(owners) == 49, "panel")
        audit = Counter()
        for uid, (stamp, batch) in zip(owners, trace, strict=True):
            consent()
            report = recover(records, uid)
            require(digest(report) == stamp, "teacher totals")
            audit.update(folds=1)
            group = [(who, key, calls) for who, key, calls in cases if who == uid]
            for (_, key, calls), (code, outcomes) in zip(group, batch, strict=True):
                ep = min(archives["O"][key], key=lambda row: row["trial"])
                cell, menu = display(ep["messages"], db, uid, consent, calls)
                require(cell == code and set(outcomes) == set(NAMES), "scope of review")
                audit.update(tasks=1, no_order=int(cell == -1))
                for label in NAMES:
                    chosen = quote(label, cell, report)
                    expected = menu[chosen]
                    require(expected == outcomes[label], "trace mismatch")
                    audit.update(comparisons=1, waits=expected[1]["waits"], orders=expected[1]["orders"],
                                 products=expected[1]["products"], frames=len(expected[0][2]))
        consent()
        return audit
    finally:
        checker.close()


if __name__ == "__main__":
    destination, path, permissions, trace = json.load(sys.stdin)
    print(json.dumps(verify(Path(destination), path, permissions, trace), sort_keys=True, separators=(",", ":")))
