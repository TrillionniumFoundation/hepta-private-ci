"""Trusted host only. Four reviewed local method bodies, no user-facing or external systems."""
import ast
from collections import Counter, defaultdict
from hashlib import sha256
import json
import re
from types import MappingProxyType, SimpleNamespace

from stream_owner import require
from .contract import ALTER, CHANGES, CHEAP, CUT, FILES, HASHES, INTENT, PINS


def checked(path, digest):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == digest, "pinned file mismatch")
    return raw


def inputs(root, sources):
    code, db, _ = [checked(root/key, sha) for key, sha in HASHES.items()]
    data = json.loads(db)
    namespace = {"__builtins__": {"ValueError": ValueError}}
    names = {"_get_order", "_get_product", "get_order_details", "get_product_details"}
    [cls] = [c for c in ast.parse(code).body if isinstance(c, ast.ClassDef) and c.name == "RetailTools"]
    allowed = []
    for fn in cls.body:
        if isinstance(fn, ast.FunctionDef) and fn.name in names:
            fn.decorator_list = []
            fn.returns = None
            for arg in fn.args.args:
                arg.annotation = None
            allowed.append(fn)
    require(len(allowed) == 4, "method set")
    exec(compile(ast.Module(allowed, []), "read_only_retail", "exec"), namespace)
    cls = type("Local", (), {k: namespace[k] for k in names})
    archives, tasks = {}, None
    for source in sources:
        name = FILES[source]
        content = json.loads(checked(root/"data/tau2/results/final"/name, PINS[name]))
        require(tasks is None or tasks == content["tasks"], "task sets")
        tasks = content["tasks"]
        grouped = defaultdict(list)
        for ep in content["simulations"]:
            grouped[ep["task_id"]].append(ep)
        require(all(len(v) == len({e["trial"] for e in v}) == 4 for v in grouped.values()), "trials")
        archives[source] = {k: sorted(v, key=lambda ep: ep["trial"]) for k, v in grouped.items()}
    selection = []
    for task in tasks:
        require(task["initial_state"] is None, "static DB")
        changes = task["evaluation_criteria"]["actions"] or []
        roster = {c["arguments"]["order_id"] for c in changes if c["name"] in CHANGES}
        if roster:
            owners = {data["orders"][oid]["user_id"] for oid in roster}
            require(len(owners) == 1, "only single-account cases")
            who = owners.pop()
            require(roster.issubset(data["users"][who]["orders"]), "trusted scope")
            selection.append((task["id"], who))
    require(len(tasks) == 114 and len(selection) == 102, "predeclared panel")
    selection.sort(key=lambda x: sha256(f"cell-v1/retail/{x[0]}".encode()).digest())
    return cls, data, archives, selection, tasks, sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).digest()


def words(x):
    return set(re.findall("[a-z0-9]+", x.lower()))


def boundary(messages):
    text, pending, completed = [], {}, []
    for i, msg in enumerate(messages):
        if msg["role"] == "assistant":
            calls = msg.get("tool_calls") or []
            if any(c["name"] in CUT for c in calls):
                return i, words(" ".join(text)), completed
            for c in calls:
                if c["name"] == "get_order_details":
                    pending[c["id"]] = c["arguments"].get("order_id")
        elif msg["role"] == "user":
            text.append(msg.get("content") or "")
        elif msg["role"] == "tool" and msg["id"] in pending:
            order = pending.pop(msg["id"])
            if not msg["error"] and order and order not in completed:
                completed.append(order)
    return len(messages), words(" ".join(text)), completed


def target(calls):
    out = Counter()
    for c in calls:
        if c["name"] in ALTER:
            p = c["arguments"]
            require(len(p["item_ids"]) == len(p["new_item_ids"]), "paired arguments")
            for old, new in zip(p["item_ids"], p["new_item_ids"]):
                out[p["order_id"], old, new] += 1
    return out


def match(value, text):
    terms = words(value)
    return bool(terms and terms <= text)


def old_fields(text, order, item):
    name = words(item["name"])
    full = match(item["name"], text)
    change = bool(INTENT & text)
    tag = match(item["item_id"], text)
    return list(map(int, (1, match(order["order_id"], text), tag, full, min(len(name & text), 3),
                          min(sum(match(x, text) for x in item["options"].values()), 3),
                          order["status"] == "delivered", change, bool(CHEAP & text),
                          full and change, tag and change)))


def option_fields(text, item, alt, floor):
    before = item["options"]
    changed = [(k, v) for k, v in alt["options"].items() if before.get(k) != v]
    hits = sum(match(v, text) for _, v in changed)
    delta = set()
    for k, value in changed:
        delta.update(words(value)-words(before.get(k, "")))
    lost = sum(match(before.get(k, ""), text) for k, _ in changed)
    low = alt["price"] == floor
    return list(map(int, (1, min(3, len(changed)), min(3, len(before)-len(changed)), min(3, hits),
                          min(3, len(text & delta)), min(3, lost), low, alt["price"] < item["price"],
                          low and bool(CHEAP & text), match(alt["item_id"], text),
                          min(3, len(changed)-hits))))


class Session:
    def __init__(self, cls, db, account, episode, consent, log):
        self.reader, self.db, self.permit, self.log = cls(), db, consent, log
        self.items, self.fields, self.pids, self.options = [], [], [], {}
        self.permit()
        messages = episode["messages"]
        self.phase = 'ready'
        self.cut, self.text, orders = boundary(messages)
        log.update(cases=1, no_cut=int(self.cut == len(messages)))
        approved = db["users"][account]["orders"]
        for oid in orders:
            if oid not in approved:
                log["outside"] += 1
                continue
            self.permit()
            self.reader.db = SimpleNamespace(orders=MappingProxyType({oid: db["orders"][oid]}))
            order = self.reader.get_order_details(oid)
            require(order["order_id"] == oid and order["user_id"] == account, "scope mismatch")
            log["orders"] += 1
            if order["status"] not in ALTER.values():
                continue
            for item in order["items"]:
                if item["product_id"] not in self.pids:
                    self.pids.append(item["product_id"])
                self.items.append((oid, item))
                self.fields.append([self.pids.index(item["product_id"]), old_fields(self.text, order, item)])
        log["empty"] += int(not self.items)

    def read(self, indexes):
        self.permit()
        require(len(set(indexes)) == len(indexes) and self.phase == 'ready', "single batch")
        self.phase = 'pending'
        projected = []
        for index in indexes:
            require(type(index) is int and 0 <= index < len(self.pids), "position")
            pid = self.pids[index]
            self.permit()
            self.reader.db = SimpleNamespace(products=MappingProxyType({pid: self.db["products"][pid]}))
            product = self.reader.get_product_details(pid)
            require(product["product_id"] == pid, "product")
            self.log["products"] += 1
            for i, (oid, item) in enumerate(self.items):
                if item["product_id"] != pid:
                    continue
                choices = [v for v in product["variants"].values()
                           if v["available"] is True and v["item_id"] != item["item_id"]]
                self.options[i] = [(oid, item["item_id"], x["item_id"]) for x in choices]
                floor = min((a["price"] for a in choices), default=None)
                projected.append([i, [option_fields(self.text, item, x, floor) for x in choices]])
        return projected

    def finish(self, positions):
        self.permit()
        require(self.phase == 'pending' and len({i for i, _ in positions}) == len(positions), "repeated item")
        self.phase = 'finished'
        targets = Counter()
        for i, j in positions:
            require(i in self.options and type(j) is int and 0 <= j < len(self.options[i]), "unread item")
            targets[self.options[i][j]] += 1
        return targets
