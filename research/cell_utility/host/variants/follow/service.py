"""Only the host sees public text. No additional read is possible after the initial pick."""
from copy import copy
from stream_owner import require
from ..contract import CHANGES
from ..source import Session, old_fields, option_fields, words

END = CHANGES | {"modify_user_address", "transfer_to_human_agents"}


class Cache:
    def __init__(self, cls):
        self.tools = cls()
        self.orders, self.products = {}, {}

    @property
    def db(self):
        return self.tools.db

    @db.setter
    def db(self, value):
        self.tools.db = value

    def get_order_details(self, key):
        self.orders[key] = self.tools.get_order_details(key)
        return self.orders[key]

    def get_product_details(self, key):
        self.products[key] = self.tools.get_product_details(key)
        return self.products[key]


def approvals(messages, start, consent):
    """Only advance after the consumer has returned an outstanding request."""
    for i in range(start, len(messages)):
        consent()
        msg = messages[i]
        if msg["role"] == "assistant" and any(c["name"] in END for c in msg.get("tool_calls") or []):
            return
        if msg["role"] == "user" and (msg.get("content") or "").strip():
            yield words(msg["content"])


def next_view(env, more):
    if more is None:
        return None
    env.permit()
    env.text |= more
    fields, options = [], []
    for i, (oid, old) in enumerate(env.items):
        fields.append([env.fields[i][0], old_fields(env.text, env.reader.orders[oid], old)])
    for i, mapping in env.options.items():
        old = env.items[i][1]
        lookup = env.reader.products[old["product_id"]]["variants"]
        variants = [lookup[new] for _, _, new in mapping]
        floor = min((v["price"] for v in variants), default=None)
        options.append([i, [option_fields(env.text, old, v, floor) for v in variants]])
    return [fields, options]


def author(env, method, ticket, turn, call, digest):
    env.permit()
    slots = call("open", ticket, method, env.fields)
    require(len(slots) <= 2, "inventory cap")
    view = [env.fields, env.read(slots)]
    actual = any(data for _, data in view[1])
    accepted, history = {}, []
    for step in range(3):
        env.permit()
        output = call("tick", ticket, step, view)
        require(output, "missing decisions")
        history.append([digest(view), output])
        env.permit()
        for key, (proposal, wait) in output.items():
            if not wait:
                require(key not in accepted, "already submitted")
                # Separate one-shot proposal state for each fork, before seeing later words.
                accepted[key] = (copy(env).finish(proposal), step, int(view is None))
        if not any(x[1] for x in output.values()):
            break
        require(step < 2 and view is not None, "no continuing past stop")
        view = next_view(env, next(turn, None))
    env.permit()
    return [slots, history], accepted, int(actual)


def sandbox(cls, db, owner, ep, consent, log):
    session = Session(lambda: Cache(cls), db, owner, ep, consent, log)
    return session, approvals(ep["messages"], session.cut, consent)
