"""Second-price checks are isolated from the support path."""
from ..direct_flight.simulator import check, digest
from ..direct_flight_purchase.buy import Event
from ..direct_flight_purchase.experiment import Recorder
from .history import INF

RULES = ("never", "local", "pooled", "first", "all")
FIELDS = ("queries", "gains", "scans", "new_delay", "all_delay", "indicated", "present",
          "repeat_cell_days", "wire", "margin", "trace")
MISSED = ("absent", "not_lower", "exhausted", "never")


class Both(Recorder):
    def __init__(self, source):
        super().__init__(source)
        self.direct = []
        self.waiting = set()

    def trigger(self, rule, triples, profiles, arms, valid):
        batch = self.batch
        retry = super().trigger(rule, triples, profiles, arms, valid)
        if any(retry):
            self.waiting.add(batch)
        for i, (q, action, item) in enumerate(self.calls[-8:]):
            if action == 0 and valid[i]:
                check(not retry[i], "valid excludes fallback")
                self.direct.append(Event(batch, i, q, item.price, any(retry)))
        return retry


def consider(src, events, rule, prices, waiting, wire):
    used, delayed = set(), set()
    trace, why = [], []
    calls = hits = scans = present = indicated = 0
    for e in events:
        slot = 3*src.roster[e.q.origin, e.q.dest]+e.q.profile
        if rule in ("first", "all"):
            choice = "buy"
        elif rule == "never":
            choice = "never"
        else:
            price = prices[rule][e.cell][slot]
            present += price != INF
            choice = "absent" if price == INF else "not_lower" if price >= e.primary else "buy"
        indicated += choice == "buy"
        if choice == "buy" and rule != "all" and e.allowance in used:
            choice = "exhausted"
        why.append(choice)
        if choice != "buy":
            trace.append(None)
            continue
        used.add(e.allowance)
        delayed.add(e.batch)
        v = src.selected(e.q, 1)
        improved = v.price is not None and v.price < e.primary
        trace.append([v.signature, improved])
        calls += 1
        hits += improved
        scans += v.scans
    check(rule == "all" or calls == len(used) <= 96, "exclusive daily right")
    check(0 <= hits <= calls <= indicated <= len(events), "accounting")
    row = [calls, hits, scans, len(delayed-waiting), len(delayed), indicated, present, calls-len(used),
           wire, 10000*hits-1000*calls-wire, digest([why, trace])]
    return row, trace, why


def audit(events, trace, reasons, wins, row):
    missed = dict.fromkeys(MISSED, 0)
    for e, observation, reason in zip(events, trace, reasons, strict=True):
        if observation is not None:
            check(reason == "buy" and observation[1] == (e.q in wins), "independent price comparison")
        elif e.q in wins:
            missed[reason] += 1
    check(row[1]+sum(missed.values()) == len(wins), "covered all improvements")
    return [missed[k] for k in MISSED]
