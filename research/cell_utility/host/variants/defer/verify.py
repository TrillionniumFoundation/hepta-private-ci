"""Separate post-decision implementation for historical requests, order scope and utility."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

from stream_owner import require
from ..access import REVIEW
from ..contract import ALTER, CHANGES, FILES, HASHES, PINS
from ..review import actions, book, digest, evidence
from ..whole.approval import Waiting
from ..whole.verify import answer, index, quote, rank, recover, samples

STOP = CHANGES.union(("transfer_to_human_agents", "modify_user_address"))
LABELS = ("J", "G", "C", "N", "U11", "S21", "R11", "P11")


def requests(sequence):
    return [(i, tool) for i, msg in enumerate(sequence) if msg["role"] == "assistant"
            for tool in (msg.get("tool_calls") or [])]


def invoice(section, previous):
    counts = Counter()
    repeated = set()
    receipts = defaultdict(list)
    for i, msg in enumerate(section):
        if msg["role"] == "tool":
            receipts[msg["id"]].append((i, msg["error"]))
    events = [(k, v) for k, v in requests(section) if v["name"] not in STOP]
    identities = {x["id"] for i, x in requests(previous)}
    for i, c in events:
        if c["name"] == "get_order_details":
            counts["order"] += 1
        elif c["name"] == "get_product_details":
            counts["product"] += 1
        else:
            counts["other"] += 1
        key = digest([c["name"], c.get("arguments")])
        if key in repeated:
            counts["repeated"] += 1
        repeated.add(key)
        ref = c["id"]
        if ref in identities:
            counts["duplicate_id"] += 1
        identities.add(ref)
        current = receipts[ref]
        if len(current) != 1 or current[0][0] <= i:
            counts["incomplete"] += 1
        elif current[0][1]:
            counts["error"] += 1
    counts["count"] = len(events)
    return dict(counts), [v for _, v in events]


def interval(seq, cut):
    j = cut
    while j < len(seq):
        item = seq[j]
        if item["role"] == "assistant" and STOP.intersection(
                c["name"] for c in item.get("tool_calls") or []):
            return seq[cut:j+1], None
        if item["role"] == "user" and (item.get("content") or "").strip():
            return seq[cut:j], item
        j += 1
    return seq[cut:], None


def permitted(prefix, db, who, span, bill):
    outcomes = {m["id"] for m in prefix if m["role"] == "tool" and not m["error"]}
    owned = {t["arguments"].get("order_id") for _, t in requests(prefix)
             if t["name"] == "get_order_details" and t["id"] in outcomes}
    owned.intersection_update(db["users"][who]["orders"])
    variants = {k["product_id"] for oid in owned if db["orders"][oid]["status"] in ALTER.values()
                for k in db["orders"][oid]["items"]}
    if any(bill.get(t) for t in ("error", "incomplete", "duplicate_id", "other")):
        return False
    return all(v["arguments"].get("order_id") in owned if v["name"] == "get_order_details"
               else v["arguments"].get("product_id") in variants for v in span)


def material(seq, db, who, consent):
    consent()
    base = evidence(seq, db, who)
    cutoff = base[0]
    prefix = seq[:cutoff]
    charges, _ = invoice(prefix, [])
    portion, text = interval(seq, cutoff)
    bill, calls = invoice(portion, prefix)
    extra = None
    if text is not None and permitted(prefix, db, who, calls, bill):
        consent()
        extra = evidence(prefix+[text], db, who)
        require(base[5] == extra[5], "same inventory")
    return charges, (base, bill, int(text is not None), extra)


def theory(mode, recipe, state, pre, valid, targets):
    start, gap, physical, late = state
    enabled = recipe != "N"
    demand = enabled and recipe[-1] == "1"
    ahead = mode != "L" and demand
    order_count = start[1] if enabled and (not ahead or physical) else 0
    positions, chain, picks = [], [], []
    wait = int(ahead)
    if enabled and (not ahead or late is not None):
        initial = late if ahead and mode == "A" else start
        rows = initial[2]
        order = sorted(range(len(rows)), key=lambda i: -rank("R", 0, rows[i][1]))
        positions = list(dict.fromkeys(rows[i][0] for i in order))[:int(recipe[1])]
        indices = [i for p in positions for i, (k, _) in enumerate(rows) if p == k]
        chain.append(digest(rows))
        wait = int(ahead or (demand and any(start[4][i] for i in indices)))
        for view in ([late] if ahead else [start, late] if wait else [start]):
            payload = None if view is None else [view[2], [[i, view[4][i]] for i in indices]]
            chain.append(digest(payload))
        if payload is not None:
            picks = answer(recipe[0], *payload)
    permitted_turn = int(wait and late is not None)
    mark = dict(arm=recipe, slots=positions, fields=chain, orders=order_count, products=len(positions),
                waits=wait, arrived=wait*physical, usable=permitted_turn, bill=gap if wait else {}, selected=picks)
    released = sorted(start[5][i][j] for i, j in picks)
    win = int(bool(released) and valid and released == sorted(targets))
    mistake = int(bool(released) and not win)
    fee = len(positions)+order_count+wait*(3+gap["count"])-2*permitted_turn
    value = 100*win-100*mistake-fee
    score = dict(ok=win, wrong=mistake, target=int(bool(targets)), good=int(valid), cents=value,
                 history_cents=value-pre["count"])
    return [mark, score], released


def school(cases, episodes, db, consent):
    before, between, total = Counter(), Counter(), 0
    for who, key, _ in cases:
        for ep in episodes[key]:
            if ep["reward_info"]["reward"] == 1:
                consent()
                messages = ep["messages"]
                end, n = evidence(messages, db, who)[:2]
                before.update(invoice(messages[:end], [])[0])
                if n:
                    section, _ = interval(messages, end)
                    between.update(invoice(section, messages[:end])[0])
                total += sum(v["name"] not in STOP for i, v in requests(messages))
    return dict(archive_prefix=dict(before), archive_to_reply=dict(between), archive_all_reads=total)


def verify(root, path, grants, trace, prior):
    root = Path(root)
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
        for k in "GC":
            require(prior[k] == school(cases, archives[k], db, consent), "training volume")
        for uid, (stamp, batch) in zip(owners, trace, strict=True):
            consent()
            report = recover(records, uid)
            require(digest(report) == stamp, "teacher totals")
            audit.update(folds=1)
            subset = [(who, key, calls) for who, key, calls in cases if who == uid]
            for (_, key, calls), (code, pre, outcomes) in zip(subset, batch, strict=True):
                episode = min(archives["O"][key], key=lambda ep: ep["trial"])
                sequence = episode["messages"]
                cost, state = material(sequence, db, uid, consent)
                cell = index(sequence, *state[0][:2])
                names = {m+"."+tag for m in "LWA" for tag in LABELS}
                require(cell == code and set(outcomes) == names and cost == pre, "first contact")
                truth = actions(calls)
                valid = all(db["orders"][c["arguments"]["order_id"]]["status"] == ALTER[c["name"]]
                            for c in calls if c["name"] in ALTER)
                audit.update(tasks=1, initial=cost["count"])
                for policy in LABELS:
                    recipe = quote(policy, cell, report)
                    entries = {}
                    for mode in "LWA":
                        expected, entries[mode] = theory(mode, recipe, state, cost, valid, truth)
                        require(outcomes[mode+"."+policy] == expected, "independent comparison")
                        row = expected[0]
                        audit.update(paths=1, orders=row["orders"], products=row["products"], waits=row["waits"],
                                     original=row["bill"].get("count", 0))
                    audit.update(identical=int(entries["W"] == entries["L"]),
                                 reranked=int(entries["W"] != entries["A"]))
        consent()
        return audit
    finally:
        checker.close()


if __name__ == "__main__":
    print(json.dumps(verify(*json.load(sys.stdin)), sort_keys=True, separators=(",", ":")))
