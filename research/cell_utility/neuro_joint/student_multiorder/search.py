"""Read-only roster search. No evaluator or case is passed into a query decision."""
import json
from dataclasses import dataclass

from ..student_request import train as trained
from . import scenario as q

p, l, env, check = q.p, q.d.l, q.env, q.check
r = trained.r
ARMS = ("pooled_guard", "pooled_raw", *trained.SOURCES, "serial", "all")
MAIN = ARMS[0]


@dataclass(frozen=True)
class Record:
    oid: str
    grant: object
    order: object


def scope(request, roster):
    if request.kind == "order":
        return tuple(oid for oid in roster if oid == request.token)
    return roster


def match(request, order):
    if request.kind == "order":
        return request.token == order.order_id
    if request.kind == "variant":
        return any(item.item_id == request.token for item in order.items)
    check(request.kind == "name")
    return any(item.name == request.token for item in order.items)


def choose(arm, obs, allowed, models, history):
    check(arm in ARMS)
    available = tuple(oid for oid in allowed if oid not in obs.past)
    if not available:
        return (), False, 0
    if arm == "all":
        return available, False, 0
    if arm == "serial":
        return available[:1], False, 0
    context = r.Context(obs, "tool", "order" if obs.past else "profile", not obs.past)
    trees, extra = models
    if arm.startswith("pooled"):
        candidates = r.decide(context, trees["7"]["primary"])
    else:
        base = trees[str(1 << trained.SOURCES.index(arm))]["primary"]
        candidates = trained.policy(context, history.snapshot(obs), base, extra[arm]["tool"])
    legal = tuple(o for o in available if o in candidates)
    blocked = len(candidates)-len(legal)
    if not legal and arm == MAIN:
        return available[:1], True, blocked
    return legal, False, blocked


class Client:
    def __init__(self, identity, roster, allowed, request, host, selectors):
        self.identity = identity
        self.roster = roster
        self.allowed = allowed
        self.form = request.form
        self.host = host
        self.used = set()
        self.selectors = selectors

    def read(self, batch):
        check(len(set(batch)) == len(batch) and set(batch) <= set(self.allowed) - self.used)
        prepared = []
        for oid in batch:
            args = l.propose("learned", self.selectors, env.LOOK, q.attach(self.form, oid))
            check(args == {"order_id": oid})
            prepared.append((oid, args))
        # The complete query list has to be committed before any response is read.
        self.used.update(batch)
        out = []
        for oid, args in prepared:
            granted = self.host.read(self.identity, args)
            check(granted is not None)
            grant, order = granted
            out.append(Record(oid, grant, order))
        return out


def locate(client, request, arm, models):
    seen, matches = set(), []
    history = trained.f.Fields()
    explicit = request.kind == "order"
    text = request.form.text + " " + request.token
    history.add(dict(role="user", content=text))
    references = tuple(client.allowed) if explicit else ()
    stats = dict(reads=0, rounds=0, supplement=0, filtered=0, after_first_match=0,
                 batch_with_match=0)
    if not client.allowed:
        return None, "outside", stats
    for _ in range(len(client.allowed)):
        obs = r.batch.Observation(client.roster, frozenset(seen), references, "known")
        batch, fallback, filtered = choose(arm, obs, client.allowed, models, history)
        stats["filtered"] += filtered
        stats["supplement"] += int(fallback)
        if not batch:
            return None, "stopped", stats
        stats["rounds"] += 1
        stats["reads"] += len(batch)
        if matches:
            check(request.kind == "name" and len(matches) == 1)
            stats["after_first_match"] += len(batch)
        history.add(dict(role="assistant", tool_calls=[
            dict(id=oid, name=r.batch.READ, arguments={"order_id":oid}) for oid in batch]))
        results = client.read(batch)
        seen.update(batch)
        check(seen == client.used)
        for entry in results:
            # Append only the actual response of this local student query.
            history.add(dict(role="tool", id=entry.oid, error=False,
                             content=json.dumps(entry.order.model_dump())))
            if match(request, entry.order):
                matches.append(entry)
                stats["batch_with_match"] += len(batch)-1
        if len(matches) > 1:
            return None, "ambiguous", stats
        if matches and (request.kind != "name" or len(seen) == len(client.allowed)):
            return matches[0], "identified", stats
        if len(seen) == len(client.allowed):
            return None, "not_found", stats
    raise ArithmeticError("read budget exhausted without a decision")
