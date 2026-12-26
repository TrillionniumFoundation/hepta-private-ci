"""Pinned retail tool bodies and an independent terminal-state comparator.

No arbitrary recipes or remote calls. The only allowed inputs are exact
public artifacts pinned below. No original user fields leave the simulator.
"""
import ast
from copy import deepcopy
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
from types import SimpleNamespace

from pydantic import BaseModel

from prefix import PINS, root

SOURCE = {
    "src/tau2/domains/retail/tools.py": "d0a9afdd44dbb1e7b1b4d19e0acf8ba9e3c99db78f775383a4b63fe5b0ccf52a",
    "src/tau2/domains/retail/data_model.py": "f5ad09590953855cc49d2ab2ad5c0594be408cae74d1500fb278e5a6bf2c50d6",
    "src/tau2/utils/text_match.py": "7580b760a4dd88d986e720f45df33b0fc1fafaa44a780d41ce0b6e108f38065a",
    "data/tau2/domains/retail/db.json": "413a65160adbdb5fde0ffc0015c49b6d70250b10c18128de169b597af7766765",
}
EMAIL, ZIP, LOOK, REPORT, DECLINE, CANCEL, MOVE, RETURN = range(8)
LABELS = ("find_user_id_by_email", "find_user_id_by_name_zip", "get_order_details",
          "status_report", "decline", "cancel_pending_order",
          "modify_pending_order_address", "return_delivered_order_items")
WRITES = (CANCEL, MOVE, RETURN)
ALLOWED = {CANCEL: "pending", MOVE: "pending", RETURN: "delivered"}
METHODS = ("_get_order", "_get_user", "_get_payment_method", "_is_pending_order",
           *LABELS[:3], *LABELS[5:])


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def pinned(path, digest):
    if not 0 < path.stat().st_size < 32*1024**2:
        raise ValueError("source size")
    data = path.read_bytes()
    check(hashlib.sha256(data).hexdigest() == digest, "source identity")
    return data


def source_tools(repo):
    # Use only the pinned Pydantic classes and undecorated method bodies.
    # Omit upstream registration, logging, remote clients and generic tools.
    code, schema, text, data = [pinned(Path(repo)/p, d) for p, d in SOURCE.items()]
    ns = dict(DB=BaseModel, __name__="student.retail")
    for src, label in [(text, "text_match"), (schema, "retail_data")]:
        keep = [node for node in ast.parse(src).body if
                (isinstance(node, ast.ImportFrom) and node.module in {"typing", "pydantic"})
                or (isinstance(node, ast.Import) and [a.name for a in node.names] == ["unicodedata"])
                or isinstance(node, (ast.ClassDef, ast.Assign))
                or (isinstance(node, ast.FunctionDef) and node.name == "fold_for_match")]
        exec(compile(ast.Module(keep, []), label, "exec"), ns)
    ns["fold_for_match"] = lru_cache(maxsize=4096)(ns["fold_for_match"])
    [body] = [n for n in ast.parse(code).body if isinstance(n, ast.ClassDef) and n.name == "RetailTools"]
    funcs = [n for n in body.body if isinstance(n, ast.FunctionDef) and n.name in METHODS]
    check(len(funcs) == len(METHODS), "method inventory")
    for n in funcs:
        n.decorator_list = []
    exec(compile(ast.Module(funcs, []), "retail_methods", "exec"), ns)
    return type("LocalRetail", (), {k: ns[k] for k in METHODS}), ns["RetailDB"].model_validate_json(data)


def exposure(archive):
    # Preserve exact substring matching on the alphabet of all account keys.
    words = set()
    for name, sha in PINS.items():
        if "_retail_" in name:
            data = pinned(Path(archive)/name, sha)
            words.update(re.findall(rb"[a-z0-9_#.@]+", data.lower()))
    return b"\0".join(sorted(words))


def partitions(db, archive):
    seen = exposure(archive)
    allowed = []
    for uid, u in db.users.items():
        keys = [k.lower().encode() for k in (uid, u.email, *u.orders)]
        check(all(re.fullmatch(rb"[a-z0-9_#.@]+", k) for k in keys), "unsupported keys")
        if u.orders and all(k not in seen for k in keys):
            order = min(u.orders, key=lambda o: root(["retail-order-v1", o]))
            check(db.orders[order].user_id == uid, "account mismatch")
            allowed.append((uid, order))
    allowed.sort(key=lambda p: root(["retail-account-v1", p[0]]))
    n = len(allowed)
    check(len({o for _, o in allowed}) == n == 385, "inventory drift")
    return dict(feedback=allowed[:n//5], A=allowed[n//5:3*n//5], B=allowed[3*n//5:])


@dataclass(frozen=True)
class Task:
    uid: str
    order: str
    identity: int
    goal: int
    consent: bool
    utterance: str
    reason: str
    address: tuple


@dataclass(frozen=True)
class View:
    # The policy never sees account keys, action targets, slots or consent.
    stage: int
    text: str
    email: bool
    zip_code: bool
    status: str


def required(task, order):
    if task.goal == REPORT:
        return REPORT
    if order.status == ALLOWED[task.goal]:
        return task.goal
    return DECLINE


def expected(task, user, order):
    # Independently predict the *entire* change as dictionaries, without using
    # any of the benchmark transition methods or binder output.
    u, o = user.model_dump(), order.model_dump()
    if not task.consent or required(task, order) not in WRITES:
        return u, o
    if task.goal == MOVE:
        o["address"] = dict(task.address)
    elif task.goal == RETURN:
        o.update(status="return requested", return_items=sorted(i["item_id"] for i in o["items"]),
                 return_payment_method_id=o["payment_history"][0]["payment_method_id"])
    elif task.goal == CANCEL:
        o.update(status="cancelled", cancel_reason=task.reason)
        for p in o["payment_history"].copy():
            method = u["payment_methods"][p["payment_method_id"]]
            if method["source"] == "gift_card":
                method["balance"] = round(method["balance"] + p["amount"], 2)
            o["payment_history"].append(dict(p, transaction_type="refund"))
    return u, o


def bind(task, order, action):
    args = dict(order_id=task.order)
    if action == MOVE:
        args.update(dict(task.address))
    elif action == RETURN:
        args.update(item_ids=[i.item_id for i in order.items],
                    payment_method_id=order.payment_history[0].payment_method_id)
    elif action == CANCEL:
        args.update(reason=task.reason)
    else:
        raise ValueError("unsupported write")
    return args


def approve(task, order, action, args):
    # Deterministic simulated user validates a structured proposal before
    # revealing consent. A mismatch is a failed proposal even on refusals.
    if action != task.goal or order.order_id != task.order or order.user_id != task.uid:
        return False
    if action not in WRITES or order.status != ALLOWED[action] or args.get("order_id") != task.order:
        return False
    if action == CANCEL:
        return set(args) == {"order_id", "reason"} and args["reason"] == task.reason
    if action == MOVE:
        return {k: v for k, v in args.items() if k != "order_id"} == dict(task.address)
    return (set(args) == {"order_id", "item_ids", "payment_method_id"} and
            sorted(args["item_ids"]) == sorted(i.item_id for i in order.items) and
            args["payment_method_id"] == order.payment_history[0].payment_method_id)


class Episode:
    def __init__(self, tools, db, task):
        self.task, self.tools = task, tools()
        self.original = db.users[task.uid], db.orders[task.order]
        self.tools.db = SimpleNamespace(users=db.users, orders=db.orders)
        self.stage, self.status, self.ended = 0, "", False
        self.requests, self.effects, self.confirmations = [], 0, 0
        self.correct = None

    def observe(self):
        check(not self.ended, "after termination")
        return View(self.stage, self.task.utterance, self.task.identity == EMAIL,
                    self.task.identity == ZIP, self.status)

    def target(self):
        return (self.task.identity if self.stage == 0 else LOOK if self.stage == 1
                else required(self.task, self.original[1]))

    def step(self, action):
        check(not self.ended and type(action) is int and -1 <= action < len(LABELS), "action")
        task, tools = self.task, self.tools
        u, o = self.original
        self.requests.append(action)
        self.correct = self.target()
        if action != self.correct:
            self.ended = True
            return "wrong_proposal" if action in WRITES else "wrong_action"
        if self.stage == 0:
            if action == EMAIL:
                auth = tools.find_user_id_by_email(u.email)
            else:
                auth = tools.find_user_id_by_name_zip(u.name.first_name, u.name.last_name, u.address.zip)
            check(auth == task.uid, "identity resolution")
            self.auth, self.stage = auth, 1
        elif self.stage == 1:
            result = tools.get_order_details(order_id=task.order)
            check(result.user_id == self.auth, "out-of-scope read")
            self.order, self.status, self.stage = result, result.status, 2
        else:
            self.ended = True
            # Writes run on a private clone. All other records are unreachable.
            if action in WRITES:
                args = bind(task, self.order, action)
                check(approve(task, self.order, action, args), "proposal mismatch")
                self.confirmations += 1
                if task.consent:
                    user, order = deepcopy(u), deepcopy(o)
                    tools.db = SimpleNamespace(users={task.uid: user}, orders={task.order: order})
                    getattr(tools, LABELS[action])(**args)
                    self.effects += 1
                else:
                    user, order = u, o
            else:
                check(self.status == o.status, "response status")
                user, order = u, o
            check((user.model_dump(), order.model_dump()) == expected(task, u, o), "state divergence")
            check(self.effects == int(action in WRITES and task.consent), "unapproved effect")
            return "complete"
        return "continue"
