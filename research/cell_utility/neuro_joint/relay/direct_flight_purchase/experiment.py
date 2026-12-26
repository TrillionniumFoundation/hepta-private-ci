from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_retry.policy import FIELDS as BASE_FIELDS, PRIMARY, decide, path
from .buy import Event, PRICES, RULES, FIELDS, buy


class Recorder:
    """Read only the chosen responses already returned to a local caller."""
    def __init__(self, source):
        self.source, self.setup, self.initial = source, source.setup, source.initial
        self.calls, self.events, self.batch = [], [], 0

    def selected(self, q, arm):
        item = self.source.selected(q, arm)
        self.calls.append((q, arm, item))
        return item

    def trigger(self, rule, triples, profiles, arms, valid):
        check(rule == "conditional", "base rule")
        retry = decide(rule, triples, profiles, arms, valid)
        pending = self.calls[-8:]
        check(len(pending) == 8, "batch")
        for i, (q, a, item) in enumerate(pending):
            check(q.profile == profiles[i] and a == arms[i] and (item.price is not None) == valid[i],
                  "frozen local input")
            if a == 1 and valid[i] and triples[i]:
                check(not retry[i] and not (triples[i] >> profiles[i] & 1), "price eligibility")
                self.events.append(Event(self.batch, i, q, item.price, any(retry)))
        self.batch += 1
        return retry


def diagnostic(src, queries, arms, retries, events, base_score):
    improved = {e.q for e in events if not src.truth[e.q][1]}
    slots = {event.allowance for event in events if event.q in improved}
    check(len({event.q for event in events}) == len(events), "one opportunity per request")
    cheap = lost_direct = lost_transfer = no_answer = 0
    for q, action, attempt in zip(queries, arms, retries, strict=True):
        delivered = 1-action if attempt else action
        hit = src.truth[q][delivered]
        cheap += hit
        if hit or not max(src.truth[q]) or q in improved:
            continue
        if src.selected(q, delivered).price is None:
            no_answer += 1
        elif delivered:
            lost_transfer += 1
        else:
            lost_direct += 1
    check(cheap == base_score and
          sum(max(v) for v in src.truth.values()) == cheap+len(improved)+lost_direct+lost_transfer+no_answer,
          "base and missed opportunities")
    return dict(base=cheap, outside_feasible_direct=lost_direct, outside_feasible_transfer=lost_transfer,
                outside_empty=no_answer, available=len(improved), cap_best=len(slots),
                cap_loss=len(improved)-len(slots)), improved


def perform(src, reverse, times, prior, previous=None):
    start = tick()
    panels, audit = [], []
    for i, seed in enumerate(SEEDS):
        tasks, batches = inputs(src, seed)
        recorder = Recorder(src)
        raw, arms, flags = path(recorder, batches, 4, PRIMARY, reverse, recorder.trigger)
        check(recorder.batch == 576 and raw == prior["panels"]["4"][i][PRIMARY], "base transcript")
        baseline = dict(zip(BASE_FIELDS, raw, strict=True))
        events = recorder.events
        if previous:
            check(previous["fields"][0] == "cheap", "base score column")
            observed, winners = diagnostic(src, [q for qs in tasks for q in qs], arms,
                                           flags, events, previous["rows"]["4"][i][PRIMARY][0])
            audit.append(observed)
        outcomes = {}
        for price in PRICES:
            strategies = {}
            for rule in RULES:
                row, paid = buy(src, events, price, rule)
                if previous:
                    check(all(v is None or v == (e.q in winners) for v, e in zip(paid, events, strict=True)),
                          "strict purchase value")
                    check(row[1] <= len(winners) <= row[1]+len(events)-row[0], "unobserved bounds")
                    check(rule == "all" or row[1] <= observed["cap_best"], "hindsight ceiling")
                strategies[rule] = row
            outcomes[str(price)] = strategies
        count = [sum(e.cell == j for e in events) for j in range(8)]
        panels.append(dict(candidate_counts=count, base_path=baseline["path"],
                           events=digest([[e.batch, e.cell, e.q.profile, e.delayed] for e in events]),
                           prices=outcomes))
    times["rollout"] = elapsed(start)
    observed = dict(seeds=list(SEEDS), fields=list(FIELDS), panels=panels)
    return observed, audit


def summarize(observed, audit):
    summary = {}
    for price in PRICES:
        by_rule = {}
        for rule in RULES:
            values = [dict(zip(FIELDS, p["prices"][str(price)][rule], strict=True))
                      for p in observed["panels"]]
            cols = values[1:]
            totals = {key: sum(v[key] for v in cols) for key in
                      ("queries", "gains", "net_cents", "extra_rounds", "rounds", "scans",
                       "cold_starts", "no_history", "repeat_cell_days")}
            net = [v["net_cents"] for v in cols]
            c, h = totals["queries"], totals["gains"]
            n = sum(sum(v["candidate_counts"]) for v in observed["panels"][1:])
            check(totals["net_cents"] == h*100-price*c, "price accounting")
            by_rule[rule] = dict(totals=totals, minimum=min(net), maximum=max(net),
                                 original=values[0]["net_cents"], wins=sum(x > 0 for x in net),
                                 interval=[h, h+n-c], break_even=[h, c] if c else None)
        summary[str(price)] = by_rule
    nominal = summary["10"]
    passed = nominal["uniform"]["totals"]["net_cents"] > max(0, nominal["first"]["totals"]["net_cents"])
    return dict(placements=audit, summary=summary, passed=passed and nominal["uniform"]["minimum"] >= 0)
