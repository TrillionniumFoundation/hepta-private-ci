"""Capped background, no borrowing, all decisions before that batch's results."""
from collections import defaultdict
from dataclasses import dataclass

from ..direct_flight.simulator import check
from ..direct_flight_float.ledger import Activity, ledger
from ..direct_flight_reserve.dynamic import physical, inspect

HOLD = 512
CAPS = (0,500,512,1000,1500,1535,1548,1608,2000,2704,9500,9535,9548,9608,10000,20000)
REWARD = 8000
POLICIES = ("quota","refill","visible")
FIELDS = ("started","no_requests","all_served","partial","all_denied","unopened_rights",
          "received","denied","admitted","sales","tool","reward","buyer","other","price","audit",
          "net","unused","no_sale","no_cost")


@dataclass(frozen=True)
class Offer:
    when: int
    buyer_control: int
    outcomes: tuple


def describe(e):
    """Each outcome excludes the separately held buyer-control fee."""
    c = 13*int(e.buyer != 0)
    finish = []
    for k in range(2+2*len(e.offers)):
        item = physical(e,k)
        # Code zero now withholds permission *after* the initial buyer request.
        rem = item.before-c if k else 0
        check(0 <= rem <= rem+item.after <= 96, "additional controls")
        finish.append(Activity(rem,1,item.after,item.sales))
    return Offer(e.batch, c, tuple(finish))


def bound(item, mode):
    return max(1000+x.before+x.after+(0 if mode == "instant" else REWARD*x.sales) for x in item.outcomes)


def uniform(mode):
    return 1096+(0 if mode == "instant" else REWARD)


def arrival(items):
    batches = defaultdict(list)
    for i,e in enumerate(items):
        batches[e.when].append(i)
    return batches


def serve(items, actual, balance, mode, method):
    """The chooser gets the current item. It never receives the final audit or price bill."""
    check(method in POLICIES and balance >= 0, "service rule")
    if balance < HOLD:
        return 0, balance
    free = balance-HOLD
    quota = free//uniform(mode)
    selected, due = 0, defaultdict(int)
    for j, group in sorted(arrival(items).items()):
        for d in list(due):
            if d < j//48:
                free += due.pop(d)
        available = free
        chosen = []
        for i in group:
            limit = bound(items[i], mode) if method == "visible" else uniform(mode)
            if available >= limit and (method != "quota" or quota):
                available -= limit
                selected |= 1 << i
                chosen.append(i)
                if method == "quota":
                    quota -= 1
        # No branch above consults a current answer, including an unadmitted check.
        responses = [items[i].outcomes[actual[i]] for i in chosen]
        free -= sum(1000+z.before+z.after for z in responses)
        check(free >= 0, "funded checks")
        hits = sum(z.sales for z in responses)
        if mode == "instant":
            free += 10000*hits
        else:
            day = 13 if mode == "after_audit" else j//48+int(mode == "next_close")
            due[day] += 10000*hits
        free -= REWARD*hits
        check(free >= available >= 0, "funded grants")
    # No further admissions. Close only after the remaining credits arrive.
    return selected, free+sum(due.values())


def account(items, actual, balance, mode, method, wire, fee):
    selected, free = serve(items, actual, balance, mode, method)
    if balance < HOLD:
        return [0]*5+[len(items)]+[0]*13+[1]
    outcomes = [e.outcomes[actual[i]] for i,e in enumerate(items) if selected >> i & 1]
    n = len(outcomes)
    hits = sum(v.sales for v in outcomes)
    buyer = sum(e.buyer_control for e in items)
    other = sum(z.before+z.after for z in outcomes)
    net = 10000*hits-1000*n-REWARD*hits-buyer-other-wire-fee
    unused = HOLD-buyer-wire-fee
    check(unused >= 0 and free+unused == balance+net and balance+net >= 0, "release unused hold")
    return [1, int(not items), int(n > 0 and n == len(items)), int(0 < n < len(items)),
            int(n == 0 and bool(items)), 0, len(items), len(items)-n, n, hits, 1000*n, REWARD*hits,
            buyer, other, wire, fee, net, unused, int(not hits), 0]


def safe_minimum(items, subset, mode):
    """Independent protected bound on a chosen all-consenting arrival sequence."""
    debt, peak = 0, 0
    dues = defaultdict(int)
    for j, group in sorted(arrival(items).items()):
        for d in list(dues):
            if d < j:
                debt -= dues.pop(d)
        chosen = [items[i] for i in group if subset >> i & 1]
        reserved = sum(bound(item, mode) for item in chosen)
        peak = max(peak, debt+reserved)
        for item in chosen:
            actual = item.outcomes[3]
            debt += 1000+actual.before+actual.after+REWARD
            if mode == "instant":
                debt -= 10000
            else:
                day = 13 if mode == "after_audit" else j//48+int(mode == "next_close")
                dues[day*48+47] += 10000
    return HOLD+peak


def known_minimum(items, subset, mode, prices, fee):
    """Fully informed comparison. Even this cannot use money not yet collected."""
    planned = {}
    for j, group in arrival(items).items():
        bills = [items[i].outcomes[3] for i in group if subset >> i & 1]
        before = sum(items[i].buyer_control for i in group)+sum(v.before for v in bills)
        planned[j] = Activity(before,len(bills),sum(v.after for v in bills),len(bills))
    return inspect(ledger(planned,prices,fee,REWARD,mode))[0]


def plans(items, prices, fee, mode):
    return [[safe_minimum(items, s, mode), known_minimum(items, s, mode, prices, fee)]
            for s in range(1 << len(items))]


def upper(costs, balance):
    return [max((s.bit_count() for s,row in enumerate(costs) if row[j] <= balance), default=0)
            for j in (0,1)]
