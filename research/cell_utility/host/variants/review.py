"""Different interpreter and implementation: no imports of source, model, consumer, or driver."""
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from stream_owner import require
from .access import Gate, REVIEW
from .contract import ALTER, BUDGETS, CHANGES, CHEAP, CUT, FILES, HASHES, INTENT, METHODS, PINS, Q


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def book(path, fingerprint):
    b = path.read_bytes()
    require(sha256(b).hexdigest() == fingerprint, "public input")
    return json.loads(b)


def evidence(row, db, uid):
    parts, logs = [], {}
    seen = {}
    cut = len(row)
    for i, record in enumerate(row):
        if record["role"] == "user":
            parts.extend(re.findall("[a-z0-9]+", (record.get("content") or "").lower()))
        if record["role"] == "assistant":
            batch = record.get("tool_calls") or []
            if CUT & {v["name"] for v in batch}:
                cut = i
                break
            for c in batch:
                if c["name"] == "get_order_details":
                    seen[c["id"]] = c["arguments"].get("order_id")
        if record["role"] == "tool" and not record["error"]:
            order = seen.pop(record["id"], None)
            if order and order in db["users"][uid]["orders"]:
                logs[order] = db["orders"][order]
    text = set(parts)

    def split(v):
        return set(filter(None, re.split("[^a-z0-9]+", v.lower())))

    def full(v):
        return int(bool(split(v)) and not (split(v)-text))

    change = int(not text.isdisjoint(INTENT))
    thrift = int(not text.isdisjoint(CHEAP))
    index, items, rows, all_choices, matches = {}, [], [], {}, {}
    for order, details in logs.items():
        require(details["user_id"] == uid, "matching owner")
        if details["status"] not in ("pending", "delivered"):
            continue
        for item in details["items"]:
            pid = item["product_id"]
            j = index.setdefault(pid, len(index))
            title, tag = full(item["name"]), full(item["item_id"])
            num = len([w for w in split(item["name"]) if w in text])
            attrs = item["options"]
            arr = [1, full(order), tag, title, min(3, num), min(3, sum(map(full, attrs.values()))),
                   int(details["status"] == "delivered"), change, thrift, title*change, tag*change]
            i = len(items)
            rows.append([j, arr])
            items.append((order, item["item_id"]))
            alternatives = [v for x, v in db["products"][pid]["variants"].items()
                            if v["available"] is True and x != item["item_id"]]
            choices, mapping = [], []
            for v in alternatives:
                different = set(k for k in v["options"] if v["options"][k] != attrs.get(k))
                changed = len(different)
                new = sum(full(v["options"][k]) for k in different)
                old = sum(full(attrs.get(k, "")) for k in different)
                delta = set(t for k in different for t in split(v["options"][k]) if t in text and
                            t not in split(attrs.get(k, "")))
                cheapest = int(all(q["price"] >= v["price"] for q in alternatives))
                choices.append([1, min(changed, 3), min(len(attrs)-changed, 3), min(new, 3),
                                min(len(delta), 3), min(old, 3), cheapest, int(v["price"] < item["price"]),
                                cheapest*thrift, full(v["item_id"]), min(changed-new, 3)])
                mapping.append((order, item["item_id"], v["item_id"]))
            all_choices[i] = choices
            matches[i] = mapping
    return cut, len(logs), rows, items, all_choices, matches


def actions(calls):
    return [(c["arguments"]["order_id"], old, new) for c in calls if c["name"] in ALTER
            for old, new in zip(c["arguments"]["item_ids"], c["arguments"]["new_item_ids"], strict=True)]


def labels(messages, cut):
    later = messages[cut:]
    ok = {m["id"] for m in later if m["role"] == "tool" and not m["error"]}
    return actions(c for m in later if m["role"] == "assistant"
                   for c in m.get("tool_calls") or () if c["id"] in ok)


def training(cases, episodes, db):
    out = defaultdict(list)
    for uid, key, _ in cases:
        for ep in episodes[key]:
            if ep["reward_info"]["reward"] == 1:
                sequence = ep["messages"]
                stop, _, base, items, details, maps = evidence(sequence, db, uid)
                positives = labels(sequence, stop)
                for i, old in enumerate(items):
                    hit = old in [x[:2] for x in positives]
                    out[uid].append((0, base[i][1], int(hit)))
                    if hit:
                        for j, f in enumerate(details[i]):
                            out[uid].append((1, f, int(maps[i][j] in positives)))
    return out


def solve(records, t):
    design = [x+[y] for level, x, y in records if level == t]
    cols = list(zip(*design)) if design else [()] * 12
    a = [[sum(u*v for u, v in zip(z, w))+int(j == k)*4 for j, z in enumerate(cols)]
         for k, w in enumerate(cols[:-1])]
    # Fraction-free triangularization, then rational back substitution.
    previous = 1
    for j in range(11):
        for i in range(j+1, 11):
            for r in range(j+1, 12):
                value = a[j][j]*a[i][r]-a[i][j]*a[j][r]
                require(value % previous == 0, "division")
                a[i][r] = value//previous
        previous = a[j][j]
    coeff = [0]*11
    for i in range(10, -1, -1):
        part = sum(coeff[j]*a[i][j] for j in range(i+1, 11))
        coeff[i] = (Fraction(a[i][-1])-part)/a[i][i]
    return [round(x*Q) for x in coeff]


def bucket(x, t):
    return (bool(max(x[2], x[3])), x[7]) if not t else (bool(x[4]), x[8])


def trained(corpus, hold):
    rows = {key: [v for a, records in per.items() if a != hold for v in records]
            for key, per in corpus.items()}
    union = [v for block in rows.values() for v in block]
    by_cell = defaultdict(lambda: [1, 2])
    for t, x, y in union:
        by_cell[t, bucket(x, t)][0] += y
        by_cell[t, bucket(x, t)][1] += 1
    rows["M"] = union
    coef = {k: (solve(block, 0), solve(block, 1)) for k, block in rows.items()}

    def predict(root, t, x):
        if root == "L":
            a, b = by_cell[t, bucket(x, t)]
            return round(Fraction(Q*a, b))
        if root == "R":
            if t:
                return (((x[9]*10+x[8])*10+x[3])*10+x[4])*100-10*x[10]-x[1]
            return ((x[2]*10+x[3])*100+x[4])*100+x[1]*10+x[5]
        return sum(value*coef[root][t][j] for j, value in enumerate(x))
    return predict


def audit_one(visible, truth, method, cap, score, legal=True):
    _, reads, rows, _, items, mapping = visible
    if method == "N":
        return [[], [], [], [], [0, 0, int(bool(truth)), 0, 0, 0, 0, int(legal)], digest([[], []])]
    old, new = method[0], method[-1]
    first = [score(old, 0, f) for _, f in rows]
    priority = {}
    for i in sorted(range(len(first)), key=lambda k: (first[k], -k), reverse=True):
        priority[rows[i][0]] = True
    query = list(priority)[:cap or len(priority)]
    ranks, selected, proposed, options = [], [], [], []
    for product in query:
        for i, (owner, x) in enumerate(rows):
            if owner != product:
                continue
            choices = items[i]
            options.append([i, choices])
            values = [score(new, 1, v) for v in choices]
            ranks.append(values)
            if not values:
                continue
            j = max(range(len(values)), key=values.__getitem__)
            if old == "R":
                v = choices[j]
                issue = v[9] or max(x[2:5]) and max(v[8], v[4], min(x[7], v[3]))
            else:
                issue = first[i]*2 > Q
            if issue:
                selected.append([i, j])
                proposed.append(mapping[i][j])
    correct = legal and sorted(proposed) == sorted(truth)
    hits = sum(min(proposed.count(z), truth.count(z)) for z in set(proposed))
    result = [int(bool(truth) and correct), int(bool(proposed) and not correct), int(bool(truth)),
              reads, len(query), len(proposed), hits, int(legal)]
    return [first, query, ranks, selected, result, digest([rows, options])]


def oracle(visible, truth, log, db, calls):
    if not truth:
        return True
    log["replacement"] += 1
    _, _, rows, items, _, mapping = visible
    needed = set()
    possible = True
    for call in calls:
        if call["name"] in ALTER:
            if db["orders"][call["arguments"]["order_id"]]["status"] != ALTER[call["name"]]:
                possible = False
    status_valid = possible
    log["status_conflicts"] += int(not status_valid)
    by_item = Counter(items)
    for t in truth:
        if t[:2] not in by_item or by_item[t[:2]] <= 0:
            possible = False
            log["missing_old_pairs"] += 1
        else:
            by_item[t[:2]] -= 1
            i = items.index(t[:2])
            if t not in mapping[i]:
                possible = False
                log["unavailable_pairs"] += 1
            needed.add(rows[i][0])
    for k in BUDGETS:
        log["feasible"+str(k)] += int(possible and (not k or len(needed) <= k))
    return status_valid


def review(root, sources, trace, gate, grants):
    gate.check(grants, REVIEW)
    db = book(root/"data/tau2/domains/retail/db.json", HASHES["data/tau2/domains/retail/db.json"])
    sims = {}
    for k in sources+"O":
        fn = FILES[k]
        raw = book(root/"data/tau2/results/final"/fn, PINS[fn])
        sims[k] = defaultdict(list)
        for ep in raw["simulations"]:
            sims[k][ep["task_id"]].append(ep)
    cases = []
    for task in raw["tasks"]:
        calls = task["evaluation_criteria"]["actions"] or []
        owners = {db["orders"][c["arguments"]["order_id"]]["user_id"]
                  for c in calls if c["name"] in CHANGES}
        if owners:
            require(len(owners) == 1, "owner")
            cases.append((next(iter(owners)), task["id"], calls))
    cases.sort(key=lambda case: sha256(("cell-v1/retail/"+str(case[1])).encode()).hexdigest())
    require(len(cases) == 102 == len(trace), "review scope")
    corpus = {k: training(cases, sims[k], db) for k in sources}
    log = Counter()
    for uid in dict.fromkeys(c[0] for c in cases):
        gate.check(grants, REVIEW)
        predict = trained(corpus, uid)
        log["folds"] += 1
        for who, identifier, calls in cases:
            if who != uid:
                continue
            expected = trace[log["cases"]]
            ep = min(sims["O"][identifier], key=lambda v: v["trial"])
            view = evidence(ep["messages"], db, who)
            truth = actions(calls)
            valid = oracle(view, truth, log, db, calls)
            log.update(cases=1, no_cut=int(view[0] == len(ep["messages"])),
                       no_eligible=int(not view[2]), reference_pairs=len(truth))
            for method in (METHODS if len(sources) == 2 else ("G",)):
                for cap in BUDGETS:
                    v = audit_one(view, truth, method, cap, predict, valid)
                    require(v == expected[method+str(cap)], "independent mismatch")
                    log.update(comparisons=1, old_scores=len(v[0]), new_scores=sum(map(len, v[2])))
    gate.check(grants, REVIEW)
    return log


if __name__ == "__main__":
    folder, path, permissions, keys, transcript = json.load(sys.stdin)
    checker = Gate(path)
    try:
        print(json.dumps(review(Path(folder), keys, transcript, checker, permissions),
                         sort_keys=True, separators=(",", ":")))
    finally:
        checker.close()
