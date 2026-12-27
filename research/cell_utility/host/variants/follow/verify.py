"""Independent implementation. No interpreter, ranking model, or service imports."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

from stream_owner import require
from ..access import REVIEW
from ..contract import ALTER, CHANGES, FILES, HASHES, PINS, Q
from ..review import actions, audit_one, book, digest, evidence, trained, training
from .permission import Waiting


def windows(seq, db, uid, consent):
    consent()
    view = evidence(seq, db, uid)
    yield view
    head = seq[:view[0]]
    for k in range(view[0], len(seq)):
        consent()
        item = seq[k]
        if item["role"] == "assistant":
            names = {c["name"] for c in item.get("tool_calls") or []}
            if names.intersection(CHANGES | {"modify_user_address", "transfer_to_human_agents"}):
                break
        if item["role"] == "user" and (item.get("content") or "").strip():
            head.append(item)
            yield evidence(head, db, uid)


def proposed(method, rows, options, score):
    standard, strict, ambiguous = [], [], False
    for i, variants in options:
        if variants:
            x = rows[i][1]
            j = max(range(len(variants)), key=lambda k: score(method, 1, variants[k]))
            v = variants[j]
            if method == "R":
                go = v[9] or max(x[2:5]) and max(v[8], v[4], min(x[7], v[3]))
            else:
                go = 2*score(method, 0, x) > Q
            if go:
                standard.append([i, j])
            if x[7] == 1 and max(x[2:4]) == 1:
                matches = []
                for k, alt in enumerate(variants):
                    if alt[9] == 1 or (alt[10] == 0 and alt[1] >= 1):
                        matches.append([i, k])
                ambiguous |= len(matches) > 1
                strict.extend(matches)
    return standard, ([] if ambiguous else strict)


def result(pairs, target, valid, reads, products, waits, miss, eligible):
    ok = int(valid and bool(target) and sorted(pairs) == sorted(target))
    bad = int(bool(pairs) and not ok)
    balance = 100*ok-100*bad-reads-products-waits-2*miss
    return [ok, bad, int(bool(target)), reads, products, waits, miss, eligible, int(valid), balance]


def replay(window, method, score, truth, valid, counters):
    view = next(window)
    _, reads, rows, _, choices, mapping = view
    baseline = audit_one(view, truth, method, 2, score, valid)
    priority = sorted(range(len(rows)), key=lambda i: -score(method, 0, rows[i][1]))
    slots = list(dict.fromkeys(rows[i][0] for i in priority))[:2]
    selected = [i for pid in slots for i, (p, x) in enumerate(rows) if p == pid]
    eligible = int(any(choices[i] for i in selected))
    todo = [m+s for m in ("RFD" if method == "R" else method)
            for s in (("", "t") if m == "D" else ("0", "1", "2", "1t", "2t"))]
    history, outcomes = [], {}
    while todo:
        k = len(history)
        require(k <= 2, "time")
        if k:
            view = next(window, None)
        if view is None:
            marker = digest(None)
        else:
            require(view[1] == reads and view[5] == mapping, "inventory changed")
            options = [[i, view[4][i]] for i in selected]
            current = proposed(method, view[2], options, score)
            if not k:
                first = current
            marker = digest([view[2], options])
        output = {}
        for name in todo:
            wait, pos = False, []
            if view is not None:
                pair = first if name[-1] == "t" else current
                pos = pair[0 if name[0] == method else 1]
                if eligible:
                    wait = k < 2 and len(pos) == 0 if name.startswith("D") else name[1] > str(k)
            output[name] = [pos, wait]
            if not wait:
                pairs = [mapping[i][j] for i, j in pos]
                outcomes[name] = result(pairs, truth, valid, reads, len(slots), k, int(view is None), eligible)
        counters.update(frames=1, decisions=len(todo), waits=sum(v[1] for v in output.values()))
        history.append([marker, output])
        todo = [p for p in todo if p not in outcomes]
    initial = outcomes[method+"0"]
    require(slots == baseline[1] and history[0][0] == baseline[5]
            and history[0][1][method+"0"] == [baseline[3], False]
            and initial[:5] == baseline[4][:5], "original two-read baseline")
    counters.update(paths=len(outcomes), rankings=1, initial_matches=1)
    return [slots, history], outcomes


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
        require(len(cases) == 102 == len(trace), "review scope")
        corpus = {k: training(cases, archives[k], db) for k in "GC"}
        counts = Counter()
        for uid in dict.fromkeys(row[0] for row in cases):
            consent()
            score = trained(corpus, uid)
            counts["folds"] += 1
            for who, key, calls in cases:
                if who == uid:
                    observed = min(archives["O"][key], key=lambda ep: ep["trial"])
                    truth = actions(calls)
                    valid = all(ALTER[c["name"]] == db["orders"][c["arguments"]["order_id"]]["status"]
                                for c in calls if c["name"] in ALTER)
                    proof = {}
                    measures = {"N": result([], truth, valid, 0, 0, 0, 0, 0)}
                    for group in "GMR":
                        window = windows(observed["messages"], db, uid, consent)
                        proof[group], data = replay(window, group, score, truth, valid, counts)
                        measures.update(data)
                    require([proof, measures] == trace[counts["cases"]], "independent disagreement")
                    counts.update(cases=1, scores=len(measures), conflicts=int(not valid))
        consent()
        return counts
    finally:
        checker.close()


if __name__ == "__main__":
    root, store, permissions, ledger = json.load(sys.stdin)
    print(json.dumps(verify(Path(root), store, permissions, ledger), sort_keys=True, separators=(",", ":")))
