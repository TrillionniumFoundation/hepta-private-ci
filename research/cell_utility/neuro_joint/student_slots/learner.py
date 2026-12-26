"""Field selection for explicit device forms. No task or database in the learned binder."""
from dataclasses import dataclass

from student import retail as env
from ..student_dialogue.control import check

ADDRESS = ("address1", "address2", "city", "state", "country", "zip")
SCHEMA = {
    env.EMAIL: ("email",),
    env.ZIP: ("first_name", "last_name", "zip"),
    env.LOOK: ("order_id",),
    env.CANCEL: ("order_id", "reason"),
    env.MOVE: ("order_id", *ADDRESS),
    env.RETURN: ("order_id", "item_ids", "payment_method_id"),
}
MODES = ("normal", "dual", "conflict", "ambiguous", "foreign", "missing", "contradiction")
POLICIES = ("learned", "ambiguous_fit", "no_write_args", "fixed", "reference")


@dataclass(frozen=True)
class Form:
    text: str
    primary: int
    dual: bool
    slots: tuple


def visible(form, receipt=None):
    rows = form.slots if receipt is None else form.slots + receipt
    out = {}
    for k, v in rows:
        out.setdefault(k, []).append(v)
    return out


def shape(param, value):
    if param == "item_ids":
        return type(value) is tuple and value and all(type(n) is str and n for n in value)
    return type(value) is str and (value != "" or param == "address2")


def fit(demonstrations):
    sources = {a: {arg: None for arg in args} for a, args in SCHEMA.items()}
    counts = {a: 0 for a in SCHEMA}
    for action, fields, expected in demonstrations:
        check(set(SCHEMA[action]) == set(expected))
        counts[action] += 1
        for arg, target in expected.items():
            if type(target) is list:
                target = tuple(target)
            matches = {key for key, values in fields.items()
                       if len(values) == 1 and shape(arg, values[0]) and values[0] == target}
            previous = sources[action][arg]
            sources[action][arg] = matches if previous is None else previous & matches
    check(min(counts.values()) >= 2)
    unique = {a: {arg: next(iter(keys)) if len(keys) == 1 else None
                  for arg, keys in choices.items()} for a, choices in sources.items()}
    return unique, counts


def bind(learned, action, fields):
    if action not in SCHEMA or action not in learned:
        return None
    args = {}
    for arg in SCHEMA[action]:
        selector = learned[action].get(arg)
        if selector is None:
            return None
        values = fields.get(selector, [])
        if len(values) != 1 or not shape(arg, values[0]):
            return None
        args[arg] = list(values[0]) if arg == "item_ids" else values[0]
    return args


def fixed(action, fields):
    """Handwritten protocol baseline, deliberately independent of the learned map."""
    lookup = {
        env.EMAIL: dict(email="contact.mail"),
        env.ZIP: dict(first_name="contact.given", last_name="contact.family", zip="contact.postcode"),
        env.LOOK: dict(order_id="request.reference"),
        env.CANCEL: dict(order_id="request.reference", reason="request.why"),
        env.RETURN: dict(order_id="request.reference", item_ids="receipt.entries",
                         payment_method_id="receipt.tender"),
        env.MOVE: dict(order_id="request.reference", **{k: f"new.{k}" for k in ADDRESS}),
    }
    return bind(lookup, action, fields)


def propose(policy, learned, action, form, receipt=None):
    check(policy in POLICIES and action in SCHEMA)
    if policy == "no_write_args" and action in env.WRITES:
        return None
    fields = visible(form, receipt)
    if policy in ("fixed", "reference"):
        return fixed(action, fields)
    return bind(learned, action, fields)
