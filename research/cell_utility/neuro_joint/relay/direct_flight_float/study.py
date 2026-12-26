from ..direct_flight.simulator import check
from ..direct_flight_grant.grant import FEES, RATES
from .ledger import ledger, publication, observations, analyze, TIMES, CAPS, STAGES

SCENARIOS = ("paid", "seller_refusal", "buyer_refusal", "all_failed")


def scenario(batches, prices, fees):
    checks = sum(v.checks for v in batches.values())
    sold = sum(v.sales for v in batches.values())
    messages = sum(v.before+v.after for v in batches.values())
    wire = sum(prices.values())
    rows = []
    for name in FEES:
        for rate in RATES:
            net = (10000-rate)*sold-1000*checks-messages-wire-fees[name]
            points = [analyze(ledger(batches, prices, fees[name], rate, time), net, rate) for time in TIMES]
            peaks = [r[2] for r in points]
            check(peaks == sorted(peaks), "earlier revenue dominates")
            rows.extend(points)
    return dict(counts=[checks,sold,messages,wire], readings=rows)


def deployment(actual, days, outcomes, prior, reverse):
    prices = publication(actual, reverse)
    check(sum(prices.values()) == prior["wire"], "exact charged price blocks")
    archive = prior["policies"]["first"]
    fees = prior["fees"]
    rows = {}
    tests = [(SCENARIOS[0], {}), (SCENARIOS[1], {"sellers":0}), (SCENARIOS[2], {"buyers":0}),
             (SCENARIOS[3], {"failures":tuple(outcomes)})]
    tests.extend((f"failure_{j}", {"failures":(num,)}) for j, num in enumerate(sorted(outcomes)))
    for name, args in tests:
        batches, state = observations(days, outcomes, **args)
        case = scenario(batches, prices, fees)
        check(case["counts"][0] == prior["paid"], "no sunk cost erased")
        if name == "paid":
            check(state.charges == archive["route"]["wire"] and state.wins == archive["route"]["wins"],
                  "same grants")
            missing = [z for p in archive["funds"] for z in p["missing"] for _ in TIMES]
            check([r[3] for r in case["readings"]] == missing, "same net costs")
        elif name in ("buyer_refusal", "seller_refusal"):
            field = "buyers" if name == "buyer_refusal" else "sellers"
            raw = archive[field]["zero"]
            check(raw[0] == case["counts"][1] == 0 and raw[2] == case["counts"][2], "refusal")
        rows[name] = case
    return dict(scenarios=rows, fees=fees, scans=prior["scans"], waits=prior["waits"])


def summarize(panels):
    out = {}
    for name in SCENARIOS:
        data = [p["scenarios"][name] for p in panels]
        result = []
        for group in zip(*(p["readings"] for p in data), strict=True):
            pre, before, peaks, losses, final, stages, _, *bad = list(zip(*group, strict=True))
            result.append(dict(peak=[min(peaks), max(peaks), sum(peaks)],
                               pre_max=max(pre), pre_loss=sum(before), loss=sum(losses),
                               temporary=sum(peaks)-sum(losses), profitable=sum(v >= 0 for v in final),
                               stage=[stages.count(i) for i in range(len(STAGES))],
                               failed=[[row.count(i) for i in range(len(STAGES))] for row in bad]))
        out[name] = result
    return out
