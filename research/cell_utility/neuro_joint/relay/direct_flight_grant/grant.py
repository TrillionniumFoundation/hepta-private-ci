"""Retrospective execution of an exclusive claim rule. No real credit is transferred."""
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction
from ..direct_flight_evidence.evidence import ITEM, BIT, WORD
from ..direct_flight_witness.price import INF, SLOTS
from ..direct_flight.simulator import check

POLICIES = ("first", "history")
NONE = 8
ALL = 255
RATES = (0, 8000, 8800, 9000)
FEES = ("absolute", "context")
WIRE = ("buyer_grant", "seller_offers", "buyer_results", "seller_results")


@dataclass(frozen=True)
class Right:
    batch: int
    buyer: int
    slot: int
    price: int
    offers: tuple  # earliest eligible published (publication, sender, price) for each sender

    @property
    def number(self):
        return self.batch*8+self.buyer


def visible(actual, notices):
    """Compile causal bid prefixes. Never supply final prices to the selector."""
    agenda = defaultdict(list)
    for buyer, rows in enumerate(notices):
        for j, key, price in rows:
            if not key & 32768:
                agenda[j//48].append((j, buyer, key, price))
    days, seen_t, seen_b = [], set(), set()
    for day in range(12):
        submissions, public = defaultdict(list), {}
        distinct = [set() for _ in range(8)]
        for t in range(12*day+1, 12*day+12):
            for i, row in enumerate(actual[t]):
                for slot, x in row.items():
                    if x < public.get(slot, INF):
                        submissions[slot].append((t, i, x))
                        distinct[i].add(slot)
            for row in actual[t]:
                for k, x in row.items():
                    public[k] = min(public.get(k, INF), x)
        requirements = []
        for j, buyer, k, x in sorted(agenda[day]):
            check((day, k) not in seen_t and (day, buyer) not in seen_b, "nonunique purchase")
            seen_t.add((day, k))
            seen_b.add((day, buyer))
            earliest = {}
            for t, i, p in submissions[k]:
                if 4*t <= j and p < x and i != buyer:
                    earliest.setdefault(i, (t, i, p))
            check(earliest, "no qualifying earlier submitted price")
            requirements.append(Right(j, buyer, k, x, tuple(sorted(earliest.values()))))
        days.append((requirements, tuple(map(len, distinct))))
    check(sum(len(items) for items, _ in days) == sum(map(len, agenda.values())), "calendar")
    return days


def exchange(event, code, request=None):
    """Three-frame question, response and receipt or a two-frame result and receipt."""
    packet = BIT.pack(event, code)
    number, out = BIT.unpack(packet)
    receipt = WORD.pack(number)
    check(WORD.unpack(receipt)[0] == event and out == code, "acknowledgment")
    if request is None:
        return len(packet)+len(receipt)
    inquiry = ITEM.pack(event, *request)
    check(ITEM.unpack(inquiry) == (event, *request), "question")
    return len(inquiry)+len(packet)+len(receipt)


class Session:
    def __init__(self, policy, sellers=ALL, buyers=ALL):
        check(policy in POLICIES and 0 <= sellers <= ALL and 0 <= buyers <= ALL, "participation")
        self.policy, self.sellers, self.buyers = policy, sellers, buyers
        self.proposed, self.wins = [0]*8, [0]*8
        self.charges, self.attempts = [0]*4, 0
        self.reserved, self.done = {}, set()
        self.slots, self.buy_dates = set(), set()

    def reserve(self, event, specified=None):
        d, i, k = event.batch//48, event.buyer, event.slot
        check(0 <= event.batch < 576 and 0 <= i < 8 and 0 <= k < SLOTS and 0 <= event.price < INF, "request")
        check((d, k) not in self.slots and (d, i) not in self.buy_dates, "duplicate grant")
        choices = list(event.offers)
        check(len({s for _, s, _ in choices}) == len(choices) and choices, "publisher set")
        for t, s, x in choices:
            check(0 <= s < 8 and s != i and 12*d < t <= event.batch//4 and 0 <= x < event.price, "causal offer")

        def priority(offer):
            t, s, _ = offer
            rate = Fraction(1+self.wins[s], 2+self.proposed[s]) if self.policy == "history" else 0
            return -rate, t, s

        choices.sort(key=priority)
        if specified is not None:  # explicit hindsight comparison only
            choices = [row for row in choices if row[1] == specified]
            check(choices and self.sellers == self.buyers == ALL, "invalid assignment")
        winner = NONE
        if self.buyers >> i & 1:
            for t, s, price in choices:
                self.attempts += 1
                accepted = self.sellers >> s & 1
                if s:
                    self.charges[1] += exchange(event.number, accepted, (k, price))
                if accepted:
                    winner = s
                    break
            if i:
                self.charges[0] += exchange(event.number, winner, (k, event.price))
        self.slots.add((d, k))
        self.buy_dates.add((d, i))
        self.reserved[event.number] = (event, winner)
        return winner

    def settle(self, event, success):
        check(event.number in self.reserved and event.number not in self.done, "missing or repeated decision")
        check(type(success) is bool, "outcome")
        original, s = self.reserved[event.number]
        check(original == event, "different request")
        self.done.add(event.number)
        if s != NONE:
            if event.buyer:
                self.charges[2] += exchange(event.number, int(success))
            if s:
                self.charges[3] += exchange(event.number, int(success))
            if success:
                self.wins[s] += 1


def run(days, results, policy, sellers=ALL, buyers=ALL, chosen=None):
    state = Session(policy, sellers, buyers)
    owners = []
    for items, prior_counts in days:
        # The entire date is ranked before any of its outcomes are supplied.
        for event in items:
            forced = None if chosen is None else chosen[len(owners)]
            owners.append(state.reserve(event, forced))
        for event in items:
            state.settle(event, results[event.number])
        state.proposed = [a+b for a,b in zip(state.proposed, prior_counts, strict=True)]
    check(len(state.reserved) == len(state.done) == len(owners) == len(results), "settled once")
    check(sum(state.wins) <= len(owners), "no second sale")
    return dict(owners=owners, wins=state.wins, attempts=state.attempts, wire=state.charges)


def funds(route, paid, delivery, fee):
    g = sum(route["wins"])
    budget = 10000*g-1000*paid-delivery-fee-sum(route["wire"])
    return dict(sales=g, budget=budget, cap=budget//g if g and budget >= 0 else None,
                missing=[max(0, rate*g-budget) for rate in RATES])
