"""Truthful audit inside one retained 144-publication session."""
from struct import Struct

from ..direct_flight.simulator import check
from ..direct_flight_offer.value import INF, ORDERS, delivery, ALL

WORD = Struct("!H")
ITEM = Struct("!HHI")
BIT = Struct("!HB")
SCALE = 8*ORDERS
NAMES = ("gross", "exact_gross", "flat", "flat_test", "net", "net_test", "net_full")
COSTS = ("notice", "individual", "hidden", "questions", "hidden_rows", "bound")


def batch(kind, rows):
    """One preconfigured session and one reply per peer and kind."""
    request = WORD.pack(kind)
    check(kind in (1, 2) and len(rows) <= 50688, "kind and length")
    check(len(set((t, k & 511) for t, k, _ in rows)) == len(rows), "duplicate slot")
    payload = WORD.pack(len(rows))+b"".join(ITEM.pack(*v) for v in sorted(rows))
    received = list(ITEM.iter_unpack(payload[2:]))
    check(WORD.unpack(payload[:2])[0] == len(received) and received == sorted(rows), "frame")
    for t, k, p in received:
        if kind == 1:
            check(0 <= t < 576 and (k & 32767) < 384 and p < INF, "buyer notice")
        else:
            check(1 <= t <= 144 and t % 12 and k < 384 and p < INF, "hidden offer")
    ack = WORD.pack(kind)
    check(request == ack, "report receipt")
    return received, len(request)+len(payload)+len(ack)


def ask(t, k, price, old):
    """One outstanding query on a dedicated link to the potential sender."""
    message = ITEM.pack(t, k, price)
    when, slot, threshold = ITEM.unpack(message)
    check(1 <= when <= 144 and when % 12 and slot < 384 and threshold < INF, "asked event")
    reply = BIT.pack((when-1)*384+slot, int(old < threshold))
    j, flag = BIT.unpack(reply)
    check(divmod(j, 384) == (t-1, k) and flag in (0, 1), "individual reply")
    return bool(flag), len(message)+len(reply)+len(WORD.pack(j))


def history(frames):
    """Root sees its own minima and all accepted improving offers."""
    public, observer, private = {}, {}, {}
    first, reports = {}, [[] for _ in range(8)]
    for when in sorted(frames):
        check(1 <= when <= 144 and when % 12, "publication")
        if when % 12 == 1:
            known, truth, latest = [{} for _ in range(8)], [{} for _ in range(8)], {}
        step = frames[when]
        seen = [{} for _ in range(8)]
        for i, pairs in enumerate(step):
            for k, value in pairs.items():
                check(value < truth[i].get(k, INF), "local improvement")
                truth[i][k] = value
                if not i or value < latest.get(k, INF):
                    known[i][k] = value
                    seen[i][k] = value
                else:
                    reports[i].append((when, k, value))
        for row in seen:
            for k, value in row.items():
                latest[k] = min(latest.get(k, INF), value)
                first.setdefault((when//12, k), when)
        public[when] = latest.copy()
        observer[when] = [row.copy() for row in known]
        private[when] = [row.copy() for row in truth]
    # Build a clean ledger of increments from the observations only.
    rebuilt = {}
    for when, books in observer.items():
        prev = observer.get(when-1, [{} for _ in range(8)])
        rebuilt[when] = [{k: v for k, v in book.items() if v < prev[i].get(k, INF)}
                         for i, book in enumerate(books)]
    hidden_cost = hidden_rows = 0
    for i in range(1, 8):
        changes, n = batch(2, reports[i])
        hidden_cost += n
        hidden_rows += len(changes)
        for when, k, value in changes:
            check(k not in rebuilt[when][i], "already submitted")
            rebuilt[when][i][k] = value
    check(rebuilt == frames, "restored full tape")
    tape = [(when//12, group) for when, group in rebuilt.items() if any(group)]
    bound = 84*sum(12-v % 12 for v in first.values())
    return public, observer, private, tape, bound, hidden_rows, hidden_cost


def weigh(visible, optional):
    k, h = len(visible), len(optional)
    check(k and not visible & optional, "known qualifying price")
    return [(ORDERS//(k+h), ORDERS//k) if i in visible else
            (0, ORDERS//(k+1)) if i in optional else (0, 0) for i in range(8)]


def collect(notices, public, observer, private):
    bounds, exact = [[0, 0] for _ in range(8)], [0]*8
    cost = queries = asked = extra = 0
    for buyer, raw in enumerate(notices):
        if buyer:
            records, used = batch(1, raw)
            cost += used
        else:
            records = raw
        for j, slot, price in records:
            if slot & 32768:
                continue  # a local alternative already brought the unit
            extra += 1
            when = j//4
            check(when % 12 and public[when].get(slot, INF) < price, "remote support")
            visible = {i for i, row in enumerate(observer[when]) if row.get(slot, INF) < price}
            check(buyer not in visible and visible, "incremental buyer")
            can_hide = public.get(when-1, {}).get(slot, INF) < price
            optional = set(range(1, 8)) - visible - {buyer} if can_hide else set()
            estimate = weigh(visible, optional)
            truth = set(visible)
            for i in sorted(optional):
                ok, n = ask(when, slot, price, private[when][i].get(slot, INF))
                queries += n
                asked += 1
                if ok:
                    truth.add(i)
            check(truth == {i for i, row in enumerate(private[when]) if row.get(slot, INF) < price}, "eligibility")
            for i, (a, b) in enumerate(estimate):
                bounds[i][0] += a
                bounds[i][1] += b
                exact[i] += ORDERS//len(truth) if i in truth else 0
    return bounds, exact, extra, cost, queries, asked


def intervals(bounds, exact, actual, wire, upper):
    a, b = bounds
    check(a <= exact <= b and wire <= upper, "eligibility bounds")
    lower_cost, higher_cost = ORDERS*(wire-7*upper), ORDERS*(wire+7*upper)
    fixed = ORDERS*wire
    net = 8*actual[2]
    check(actual[0] == exact, "checked exact gross")
    x, y, z = (8*9000*n for n in (a, b, exact))
    check(z-higher_cost <= net <= z-lower_cost, "net interval")
    return [[8*a, 8*b], [8*exact]*2, [x-fixed, y-fixed], [z-fixed]*2,
            [x-higher_cost, y-lower_cost], [z-higher_cost, z-lower_cost], [net]*2]


def audit(frames, notices, previous, reverse):
    public, observer, private, tape, upper, n, cost = history(frames)
    bounds, exact, extra, basic, questions, num = collect(notices, public, observer, private)
    values = previous["values"]
    for s in range(ALL+1):
        check(list(delivery(tape, s, reverse)) == values[s][1:3], "recovered every subset cost")
    full = values[ALL]
    wire = full[1]+full[2]
    check(full[0] == extra and sum(exact) == extra*ORDERS, "eligible notices")
    measured = [intervals(bounds[i], exact[i], previous["shares"][i], wire, upper) for i in range(8)]
    return dict(costs=[basic, questions, cost, num, n, upper], intervals=measured,
                before=full[-1], after=[full[-1]-basic-z for z in (0, questions, cost)])


def sign(interval):
    a, b = interval
    check(a <= b, "valid interval")
    return "positive" if a > 0 else "negative" if b < 0 else "zero" if a == b else "unresolved"
