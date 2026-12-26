"""Charges for the full workload and the held service. No transfer of value."""
from ..direct_flight.simulator import check
from ..direct_flight_grant.grant import run, FEES
from ..direct_flight_admit.admission import describe, account, HOLD as OLD, REWARD
from .register import register, CAPPED, ARMS, HOLD, TIMES, CAPS
from .coverage import inspect


def funding(events, fee, background, net):
    items = [describe(x) for x in events]
    check(background <= HOLD, "hard cap")
    wire = background-fee-sum(x.buyer_control for x in items)
    rows = {}
    for mode in TIMES:
        block = []
        for initial in CAPS:
            # Preserve exactly the same free balance and opening threshold.
            row = account(items,(3,)*len(items),initial+OLD-HOLD,mode,"visible",wire,fee)
            check(row[0] == int(initial >= HOLD), "opening")
            if row[0]:
                row[17] -= OLD-HOLD
                check(row[17] == HOLD-background and initial+row[16] >= 0, "final cash")
                if row[8] == len(items):
                    check(row[16] == net, "all granted")
            block.append(row)
        rows[mode] = block
    return rows


def assess(frames, notices, outcomes, arm, reverse):
    registered, selected, used, counts = register(frames, notices, arm)
    capped = arm in CAPPED
    days, record = inspect(registered, selected, capped, reverse)
    events = [r for rights,_ in days for r in rights]
    subset = {e.number: outcomes[e.number] for e in events}
    check(len(events) == sum(x[-1] for x in counts) == len(subset) and all(subset.values()), "paid only")
    route = run(days,subset,"first")
    check(sum(route["wins"]) == len(events) and route["wire"][0] == 13*sum(e.buyer != 0 for e in events),
          "grant costs")
    wire = record["up"]+record["down"]
    details = {}
    for mode in FEES:
        fee = record["fees"][mode]
        hold = wire+fee+route["wire"][0]
        net = (9000-REWARD)*len(events)-wire-fee-sum(route["wire"])
        data = dict(background=hold, net=net)
        if capped:
            check(hold <= 42*sum(used)+7*12+route["wire"][0] <= HOLD, "separate charges")
            data["funding"] = funding(events,fee,hold,net)
        details[mode] = data
    return dict(record,senders=used,notices=counts,route=route,tool=1000*len(events),
                reward=REWARD*len(events),details=details)


def compare(frames, notices, outcomes, reverse, reference, admission):
    result = {a: assess(frames, notices, outcomes, a, reverse) for a in (reversed(ARMS) if reverse else ARMS)}
    original = result["free"]
    check(original["fees"] == reference["fees"] and original["route"] == reference["policies"]["first"]["route"],
          "same grants")
    check(original["up"]+original["down"] == reference["wire"] == admission["wire"], "same wire")
    for i, mode in enumerate(FEES):
        check(original["details"][mode]["net"] == reference["policies"]["first"]["funds"][i]["budget"]
              -REWARD*reference["paid"], "same net")
    return result
