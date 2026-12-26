"""Bounded local projections for a read-only subtask in a fixed simulated catalog."""
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
import re

import numpy as np

from prefix import HERE, file_bytes, require

DB = {"name": "db.json", "git_blob": "4d67b03b2d39ade5a7ab6facb2edd7ab3e013d48", "bytes": 2811616}
GOALS = {"name": "tasks.json", "git_blob": "e95a9f898b2d1f6568ea8faec78edc3767ce747d", "bytes": 345982}
LABELS = {"modify_pending_order_items", "return_delivered_order_items",
          "exchange_delivered_order_items"}
READS = {"get_order_details", "get_user_details", "find_user_id_by_email",
         "find_user_id_by_name_zip", "get_product_details", "calculate", "list_all_product_types"}
SIZES = (1, 2, 4, 8, 16, 30)


def reference(root):
    db = json.loads(file_bytes(root, DB))
    tasks = json.loads(file_bytes(root, GOALS))
    orders = db["orders"]
    goals = {}
    owners = {}
    for task in tasks:
        by_order = defaultdict(set)
        for operation in task["evaluation_criteria"]["actions"] or []:
            if operation["name"] not in LABELS:
                continue
            arg = operation["arguments"]
            key = arg["order_id"]
            m = {x["item_id"]: x["product_id"] for x in orders[key]["items"]}
            by_order[key].update(m[i] for i in arg["item_ids"])
        wanted = {k: frozenset(v) for k, v in by_order.items()
                  if 0 < len(v) < len(set(x["product_id"] for x in orders[k]["items"]))}
        if wanted:
            owner, = {orders[k]["user_id"] for k in wanted}
            owners[task["id"]] = owner
            goals[task["id"]] = wanted
    require(len(tasks) == 114 and len(goals) == 71 and len(set(owners.values())) == 36,
            "public reference")
    return orders, db["products"], owners, goals


def people(owners):
    return sorted(set(owners.values()), key=lambda v: sha256(("catalog-v1/"+v).encode()).digest())


def split(owners, fold):
    require(type(fold) is int and 0 <= fold < 6, "fold")
    held = people(owners)[6*fold:6*fold+6]
    active = [v for v in people(owners) if v not in held]
    require(len(held) == 6 and len(active) == 30 and not set(active).intersection(held), "owner")
    return active, held


def episodes(root, teacher):
    meta = json.loads((HERE/"sources.json").read_text())
    sources = [f for f in meta["objects"] if "_retail_" in f["name"]]
    require(len(sources) == 4 and type(teacher) is int and 0 <= teacher < 4, "teacher")
    source = json.loads(file_bytes(root, sources[teacher]))
    seen = set()
    for item in source["simulations"]:
        k = item["task_id"], item["trial"]
        require(k not in seen and k[1] in range(4), "duplicate episode")
        seen.add(k)
        yield item
    require(len(seen) == 456, "episode count")


def tokens(s):
    return tuple(v[:-1] if len(v) > 3 and v.endswith("s") else v
                 for v in re.findall("[a-z0-9]+", str(s).lower()))


def phrase(seq, sub):
    return bool(sub) and any(seq[i:i+len(sub)] == sub for i in range(len(seq)-len(sub)+1))


def thermometer(v, n):
    return [v >= k for k in range(1, n+1)]


def vector(items, candidates, product, words):
    rows = [x for x in items if x["product_id"] == product]
    title = tokens(rows[0]["name"])
    options = {tokens(v) for r in rows for v in r["options"].values() if v}
    prices = [v["price"] for v in items]
    price = min(v["price"] for v in rows)
    i = candidates.index(product)
    size = len(candidates)
    exact = any(str(v["item_id"]) in w or product in w for v in rows for w in words)
    bits = [exact, i == 0, i == size-1, len(rows) > 1, price == min(prices),
            price == max(prices), price < sum(prices)/len(prices), len(words) > 1]
    bits += thermometer(i, 4)+thermometer(size-1, 4)
    measures = []
    for sentences in (words, words[-1:], words[-2:]):
        seen = set(v for s in sentences for v in s)
        hit = len(seen & set(title))
        full = any(phrase(w, title) for w in sentences)
        matched = sum(any(phrase(w, part) for w in sentences) for part in options)
        fraction = hit/len(set(title))
        opts = matched/max(1, len(options))
        section = [full, fraction == 1, fraction >= .5, hit > 0,
                   title[0] in seen, title[-1] in seen, matched > 0, opts >= .5]
        section += thermometer(hit, 3)+thermometer(matched, 3)
        section += [hit > 0 and matched > 0, full and matched > 0]
        bits.extend(section)
        measures.append((full, fraction, opts))
    # Only the rule sees the unquantized fractions. No string goes into a fitted model.
    key = (exact, measures[0][0], measures[1][0], measures[0][1], measures[1][1],
           measures[0][2], measures[1][2])
    require(len(bits) == 64, "profile width")
    return bits+[1], key


@dataclass(frozen=True)
class Context:
    order: str
    products: tuple
    x: np.ndarray
    rule: tuple
    named: tuple


def context(row, words):
    items = row["items"]
    labels = tuple(dict.fromkeys(x["product_id"] for x in items))
    if len(labels) < 2:
        return None
    require(len(labels) <= 5 and all(type(p) is str for p in labels), "roster")
    xx, keys = zip(*(vector(items, labels, p, words) for p in labels), strict=True)
    rule = tuple(sorted(range(len(labels)), key=lambda i: keys[i], reverse=True))
    named = tuple((k[0], k[1]) for k in keys)
    return Context(row["order_id"], labels, np.asarray(xx, dtype=np.uint8), rule, named)


def contexts(episode, orders):
    """Read only complete prior order results. No subsequent turn can change a context."""
    words = []
    observed = set()
    pending = set()
    for m in episode["messages"]:
        if m["role"] == "user":
            if not m.get("tool_calls"):
                words.append(tokens(m.get("content") or ""))
        elif m["role"] == "assistant":
            calls = m.get("tool_calls") or []
            if any(c["name"] not in READS for c in calls):
                return
            pending = {c["arguments"].get("order_id") for c in calls
                       if c["name"] == "get_order_details"}
        elif (m["role"] == "tool" and m.get("requestor") == "assistant" and
              not m.get("error") and pending and (m.get("content") or "").lstrip().startswith("{")):
            row = json.loads(m["content"])
            key = row.get("order_id")
            if key not in pending or key in observed or key not in orders:
                continue
            require(row["items"] == orders[key]["items"], "snapshot mismatch")
            observed.add(key)
            pending.remove(key)
            sample = context(row, tuple(words))
            if sample is not None:
                yield sample


def behavior(episode, orders):
    chosen = defaultdict(set)
    for m in episode["messages"]:
        if m["role"] != "assistant":
            continue
        for call in m.get("tool_calls") or []:
            if call["name"] not in LABELS:
                continue
            args = call["arguments"]
            key = args.get("order_id")
            if key in orders:
                lookup = {x["item_id"]: x["product_id"] for x in orders[key]["items"]}
                items = args.get("item_ids", [])
                if items and all(i in lookup for i in items):
                    chosen[key].update(lookup[i] for i in items)
    return chosen


def train_data(tau, orders, owners):
    output = defaultdict(list)
    for teacher in range(3):
        for episode in episodes(tau, teacher):
            task = episode["task_id"]
            if task not in owners or episode["reward_info"]["reward"] != 1:
                continue
            owner = owners[task]
            samples = list(contexts(episode, orders))
            later = behavior(episode, orders)
            for sample in samples:
                key = sample.order
                require(orders[key]["user_id"] == owner, "account crossing")
                y = np.array([int(p in later[key]) for p in sample.products], dtype=np.uint8)
                if 0 < y.sum() < len(y):
                    output[owner].append((teacher, sample.x, y))
    return output
