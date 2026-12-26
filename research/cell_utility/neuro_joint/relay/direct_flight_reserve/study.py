from math import prod
from ..direct_flight.simulator import check
from ..direct_flight_float.ledger import publication, TIMES, CAPS
from ..direct_flight_grant.grant import RATES, FEES
from .dynamic import solve, shape, test_witness, enumerate_paths, crosscheck


def deployment(submitted, days, prior, reverse):
    events = [r for items,_ in days for r in items]
    prices = publication(submitted, reverse)
    counts = shape(events)
    paths = enumerate_paths(events, counts)
    check(len(events) == prior["scenarios"]["paid"]["counts"][0] and
          sum(prices.values()) == prior["scenarios"]["paid"]["counts"][3], "fixed workload")
    values = []
    for key in FEES:
        fee = prior["fees"][key]
        for rate in RATES:
            for mode in TIMES:
                i = len(values)
                result = solve(events, prices, fee, rate, mode)
                test_witness(events, prices, fee, rate, mode, result)
                crosscheck(paths, prices, fee, rate, mode, result)
                recorded = prior["scenarios"]["paid"]["readings"][i]
                result["observed"] = recorded[2]
                result["extreme"] = max(prior["scenarios"][k]["readings"][i][2] for k in ("paid","all_failed"))
                for p in prior["scenarios"].values():
                    actual = p["readings"][i]
                    check(actual[2] <= result["peak"] and actual[3] <= result["loss"], "included stress")
                values.append(result)
    return dict(counts=counts, product=prod(counts), enumerated=0 if paths is None else len(paths), rows=values)


def summarize(panels):
    summaries = []
    for panel in zip(*(p["rows"] for p in panels), strict=True):
        peak = [r["peak"] for r in panel]
        summaries.append(dict(maximum=max(peak), total=sum(peak), observed=max(p["observed"] for p in panel),
                              increased=sum(r["peak"] > r["observed"] for r in panel),
                              beyond_extremes=sum(r["peak"] > r["extreme"] for r in panel),
                              pre_max=max(p["before"] for p in panel), worst_loss=sum(p["loss"] for p in panel),
                              open=[sum(x <= c for x in peak) for c in CAPS],
                              states=max(p["states"] for p in panel),
                              transitions=sum(p["transitions"] for p in panel)))
    return dict(possible=sum(p["product"] for p in panels), checked=sum(p["enumerated"] for p in panels),
                summaries=summaries)
