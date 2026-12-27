"""The local host observes no additional order candidates after the initial cut."""
from collections import Counter
from hashlib import sha256

from prefix import encoded
from stream_owner import require
from ..follow.service import next_view, sandbox
from ..source import words
from ..whole.policy import ARMS
from .ledger import logbook, permits

LABELS = ("N", "J", "G", "C", "U11", "R11", "S21", "P11")
PATHS = tuple(f+"."+k for f in "LWA" for k in LABELS)


def digest(x):
    return sha256(encoded(x)).hexdigest()


def play(cls, db, owner, episode, consent, api, ticket, name, cell, cut):
    mode, policy = name.split(".")
    consent()
    result = api("screen", ticket, mode, policy, cell)
    require(isinstance(result, list), "approval")
    arm, early = result
    require(arm == "N" or (arm in ARMS and cell >= 0), "decision")
    require(early == (mode != "L" and arm.endswith("1")), "time")
    consent()
    seq = episode["messages"]
    mark = dict(arm=arm, orders=0, products=0, waits=0, arrived=0, usable=0,
                bill={}, slots=[], fields=[], selected=[])
    if arm == "N":
        return mark, Counter()
    stats = Counter()
    if early:
        mark["waits"] = 1
        mark["bill"], queries, answer = logbook(seq, cut, consent, True)
        if answer is None:
            require(api("skip", ticket) == [], "no response")
            consent()
            return mark, Counter()
        mark["arrived"] = 1
    env, _ = sandbox(cls, db, owner, episode, consent, stats)
    require(env.cut == cut, "prefix")
    mark["orders"] = stats["orders"]
    if early:
        if not permits(queries, env, mark["bill"]):
            require(api("skip", ticket) == [], "scope conflict")
            consent()
            return mark, Counter()
        mark["usable"] = 1
        consent()
        new_words = words(seq[answer]["content"])
    rank = next_view(env, new_words)[0] if early and mode == "A" else env.fields
    mark["fields"].append(digest(rank))
    slots = api("products", ticket, rank)
    require(isinstance(slots, list) and len(slots) <= int(arm[1]), "product budget")
    mark["slots"] = slots
    view = [rank, env.read(slots)]
    mark["products"] = stats["products"]
    if early and mode == "W":
        view = next_view(env, new_words)
    mark["fields"].append(digest(view))
    response = api("view", ticket, view)
    if response == "ask":
        require(not early and arm.endswith("1") and any(env.options.values()), "when eligible")
        consent()
        mark["waits"] = 1
        mark["bill"], queries, answer = logbook(seq, cut, consent, True)
        mark["arrived"] = int(answer is not None)
        mark["usable"] = int(answer is not None and permits(queries, env, mark["bill"]))
        consent()
        view = next_view(env, words(seq[answer]["content"])) if mark["usable"] else None
        mark["fields"].append(digest(view))
        response = api("view", ticket, view)
    require(isinstance(response, list) and (view is not None or not response), "outcome")
    mark["selected"] = response
    return mark, env.finish(response)


def settle(trace, submitted, pre, truth, valid):
    hit = int(bool(submitted) and valid and submitted == truth)
    wrong = int(bool(submitted) and not hit)
    missed = trace["waits"]-trace["usable"]
    price = trace["orders"]+trace["products"]+trace["waits"]+2*missed
    margin = 100*(hit-wrong)-price-trace["bill"].get("count", 0)
    return dict(ok=hit, wrong=wrong, target=int(bool(truth)), good=int(valid), cents=margin,
                history_cents=margin-pre["count"])
