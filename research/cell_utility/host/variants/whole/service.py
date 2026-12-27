"""Trusted local simulator. Only approved reads. The consumer never sees archived messages."""
from collections import Counter, defaultdict
from copy import copy
from hashlib import sha256

from prefix import encoded
from stream_owner import require
from ..contract import ALTER, CHEAP, INTENT
from ..follow.service import next_view, sandbox
from ..source import boundary, target
from .policy import ARMS, pick, select


def context(db, uid, episode, consent):
    consent()
    _, text, orders = boundary(episode["messages"])
    visible = [i for i in orders if i in db["users"][uid]["orders"]]
    if not visible:
        return -1
    return int(bool(INTENT & text))+2*int(bool(CHEAP & text))+4*int(len(visible) == 1)


def references(db, calls):
    return target(calls), all(db["orders"][c["arguments"]["order_id"]]["status"] == ALTER[c["name"]]
                              for c in calls if c["name"] in ALTER)


def matrix():
    return [[0]*len(ARMS) for _ in range(8)]


def returned(episode, cut):
    later = episode["messages"][cut:]
    ok = {m["id"] for m in later if m["role"] == "tool" and not m["error"]}
    return [c for m in later if m["role"] == "assistant"
            for c in m.get("tool_calls") or [] if c["id"] in ok]


def episode_rewards(cls, db, uid, episode, consent, log):
    """One initial read and one sequential observation shared only across training recipes."""
    cell = context(db, uid, episode, consent)
    if cell == -1:
        log["no_order"] += 1
        return cell, [0]*len(ARMS)
    record = Counter()
    env, turn = sandbox(cls, db, uid, episode, consent, record)
    pair = select("R20", env.fields)
    views = [[env.fields, env.read(pair)]]
    log.update(record)
    proposed = {}
    for stage in "01":
        for arm in ARMS:
            if arm[2] != stage:
                continue
            selected = pair[:int(arm[1])]
            indexes = [i for i, (j, _) in enumerate(env.fields) if j in selected]
            eligible = any(env.options[i] for i in indexes)
            waited = int(stage == "1" and eligible)
            current = views[waited]
            missed = int(current is None)
            pos = []
            if not missed:
                rows, options = current
                pos = pick(arm[0], rows, [[i, x] for i, x in options if i in indexes])
            fees = record["orders"]+len(selected)+waited+2*missed
            proposed[arm] = copy(env).finish(pos), fees
        if stage == "0" and any(env.options.values()):
            views.append(next_view(env, next(turn, None)))
            log.update(waits=1, missed=int(views[-1] is None))
    consent()
    ref, valid = references(db, returned(episode, env.cut))
    result = []
    for arm in ARMS:
        answer, fees = proposed[arm]
        profit = 100 if answer and answer == ref and valid else -100 if answer else 0
        result.append(profit-fees)
    return cell, result


def teach(cls, db, cases, episodes, consent, log):
    by_owner = defaultdict(matrix)
    for task, account in cases:
        consent()
        accepted = [ep for ep in episodes[task] if ep["reward_info"]["reward"] == 1]
        log.update(support=int(bool(accepted)), successful=len(accepted))
        if not accepted:
            continue
        weight = 12//len(accepted)
        require(weight*len(accepted) == 12, "trials")
        for episode in accepted:
            cell, values = episode_rewards(cls, db, account, episode, consent, log)
            if cell != -1:
                target_row = by_owner[account][cell]
                for i, value in enumerate(values):
                    target_row[i] += value*weight
    return by_owner


def combine(blocks, held):
    table = matrix()
    for account, block in blocks.items():
        if account != held:
            for a, row in zip(table, block):
                for j, value in enumerate(row):
                    a[j] += value
    return table


def play(cls, db, uid, episode, consent, call, version, arm, cell):
    consent()
    action = call("screen", version, arm, cell)
    require(action == "N" or (action in ARMS and cell >= 0), "invalid choice")
    consent()
    if action == "N":
        return [action, [], [], []], (Counter(), [], 0, 0, 0, 0)
    record = Counter()
    env, turn = sandbox(cls, db, uid, episode, consent, record)
    slots = call("products", version, env.fields)
    require(isinstance(slots, list) and len(slots) <= int(action[1]), "budget")
    view = [env.fields, env.read(slots)]
    marks = [sha256(encoded(view)).hexdigest()]
    reply = call("view", version, view)
    asked = int(reply == "ask")
    if asked:
        require(action[-1] == "1" and any(env.options.values()), "unnecessary wait")
        consent()
        view = next_view(env, next(turn, None))
        marks.append(sha256(encoded(view)).hexdigest())
        reply = call("view", version, view)
    require(isinstance(reply, list) and (view is not None or not reply), "approval or stale")
    outcome = env.finish(reply)
    return [action, slots, marks, reply], (outcome, list(env.options.values()), record["orders"],
                                           record["products"], asked, int(view is None))


def evaluate(observed, truth, valid):
    answer, options, orders, products, waits, missed = observed
    ok = int(bool(answer) and valid and truth == answer)
    wrong = int(bool(answer) and not ok)
    needed = Counter()
    for t, quantity in truth.items():
        needed[t[:2]] += quantity
    offered = Counter(block[0][:2] for block in options if block)
    legal = set(t for block in options for t in block)
    reachable = int(valid and bool(truth) and not (needed-offered) and set(truth) <= legal)
    require(ok <= reachable, "unavailable recommendation")
    return dict(orders=orders, products=products, waits=waits, missed=missed,
                eligible=int(any(options)), full=ok, wrong=wrong, positive=int(bool(truth)),
                valid=int(valid), reachable=reachable,
                cents=100*(ok-wrong)-orders-products-waits-2*missed)
