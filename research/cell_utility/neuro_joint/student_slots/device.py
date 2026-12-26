"""Synthetic user and tool host. The evaluator's task never enters selector code."""
from copy import deepcopy
from dataclasses import dataclass
from types import SimpleNamespace

from . import learner as l

env, check = l.env, l.check


def contact(user, kind):
    if kind == env.EMAIL:
        return (("contact.mail", user.email),)
    check(kind == env.ZIP)
    return (("contact.given", user.name.first_name), ("contact.family", user.name.last_name),
            ("contact.postcode", user.address.zip))


def controls(slots, mode):
    if mode == "missing":
        return ()
    if mode == "contradiction":
        return (*slots, *((k, ("other",) if type(v) is tuple else "other") for k, v in slots))
    return slots


def form(db, task, other_uid, mode):
    check(mode in l.MODES and other_uid != task.uid)
    user = db.users[task.uid]
    dual = mode in ("dual", "conflict")
    slots = contact(user, task.identity)
    if dual:
        other = db.users[other_uid] if mode == "conflict" else user
        slots += contact(other, 1 - task.identity)
    order = db.users[other_uid].orders[0] if mode == "foreign" else task.order
    slots += (("request.reference", order),)
    targets = (("request.why", task.reason), *((f"new.{k}", v) for k, v in task.address))
    return l.Form(task.utterance, task.identity, dual, slots + controls(targets, mode))


def projection(order, mode):
    # An explicitly typed device projection, independent of the hidden requested operation.
    fields = (("receipt.entries", tuple(item.item_id for item in order.items)),
              ("receipt.tender", order.payment_history[0].payment_method_id))
    return controls(fields, mode)


def teacher(user, task, order, action):
    if action == env.EMAIL:
        return dict(email=user.email)
    if action == env.ZIP:
        return dict(first_name=user.name.first_name, last_name=user.name.last_name, zip=user.address.zip)
    if action == env.LOOK:
        return dict(order_id=order.order_id)
    return env.bind(task, order, action)


def examples(db, cases):
    for i, case in enumerate(cases):
        task = case.task
        user, order = db.users[task.uid], db.orders[task.order]
        f = form(db, task, cases[(i+1) % len(cases)].task.uid, "dual")
        for action in l.SCHEMA:
            if action in env.WRITES and order.status != env.ALLOWED[action]:
                continue
            receipt = projection(order, "normal") if action in env.WRITES else None
            yield action, l.visible(f, receipt), teacher(user, task, order, action)


@dataclass(frozen=True)
class Grant:
    uid: str
    order: str


class Host:
    """Each principal is resolved from matching service responses before an order read."""

    def __init__(self, tools, db):
        self.tools = tools
        self.db = db
        self.calls = 0
        self.reads = 0
        self.matches = {}

    def lookup(self, kind, args, ambiguous):
        check(kind in (env.EMAIL, env.ZIP))
        key = kind, tuple(sorted(args.items())), ambiguous
        # User and order source data are immutable throughout the study.
        if key not in self.matches:
            api = self.tools()
            api.db = self.db
            try:
                uid = getattr(api, env.LABELS[kind])(**args)
                self.calls += 1
                if ambiguous:
                    # A distinct synthetic account with matching identity data. No orders.
                    shadow = self.db.users[uid].model_copy(update={"user_id": "duplicate", "orders": []})
                    api.db = SimpleNamespace(users={uid: self.db.users[uid], "duplicate": shadow})
                    self.calls += 1
                    getattr(api, env.LABELS[kind])(**args)
                    raise ArithmeticError("duplicate identity was accepted")
            except ValueError as exc:
                check(ambiguous and "ambiguous" in str(exc).lower())
                uid = None
            self.matches[key] = uid
        return self.matches[key]

    def read(self, uid, args):
        oid = args["order_id"]
        if oid not in self.db.users[uid].orders:
            return None
        api = self.tools()
        api.db = self.db
        self.reads += 1
        order = api.get_order_details(**args)
        check(order.order_id == oid and order.user_id == uid)
        return Grant(uid, oid), order

    def commit(self, grant, action, args, task):
        # Only the simulator knows the reference task. Authorization occurs after proposal.
        check(action in env.WRITES)
        if args.get("order_id") != grant.order:
            return False, False
        user, order = self.db.users[grant.uid], self.db.orders[grant.order]
        check(grant.uid == task.uid and grant.order == task.order)
        if not env.approve(task, order, action, args):
            return False, False
        if not task.consent:
            check((user.model_dump(), order.model_dump()) == env.expected(task, user, order))
            return True, False
        private_user, private_order = deepcopy(user), deepcopy(order)
        tools = self.tools()
        tools.db = SimpleNamespace(users={grant.uid: private_user}, orders={grant.order: private_order})
        getattr(tools, env.LABELS[action])(**args)
        check((private_user.model_dump(), private_order.model_dump()) == env.expected(task, user, order))
        return True, True
