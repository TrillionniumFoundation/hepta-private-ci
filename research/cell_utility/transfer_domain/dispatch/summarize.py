"""Summarize preregistered paired rounds without dropping slow observations."""
import json
from statistics import median
import sys

from .run import ARMS, CHUNKS, MODES, PAIRS
from ..visibility import check


def compare(a, b):
    ratios = [x / y for x, y in zip(a, b, strict=True)]
    count = sum(r > 1 for r in ratios)
    return dict(median_ratio=median(ratios), low=min(ratios), high=max(ratios),
                wins=count, passes_threshold=count >= 6 and median(ratios) > 1.10)


def summarize(r):
    n, t = r["meta"]["rows"], r["meta"]["tasks"]
    rounds = r["rounds"]
    check(len(rounds) == 7 and n > 0 and t > 0, "incomplete measurement")

    def elapsed(m, a, c):
        return [v[f"elapsed/{m}/{a}/{c}"] for v in rounds]

    rates, pairs, granularity = {}, {}, {}
    for m in MODES:
        for a in ARMS:
            granularity[f"{m}/{a}"] = compare(elapsed(m, a, 1), elapsed(m, a, 256))
            for c in CHUNKS:
                k = f"{m}/{a}/{c}"
                raw = elapsed(m, a, c)
                instrumented, p50, p95 = zip(*(v[f"latency/{k}"] for v in rounds), strict=True)
                rates[k] = dict(ns_per_row=median(raw) / n, rows_per_s=1e9 * n / median(raw),
                                p50_ns_per_call=median(p50), p95_ns_per_call=median(p95),
                                instrumented_ns_per_row=median(instrumented) / n)
        for c in CHUNKS:
            for a, b in PAIRS:
                pairs[f"{m}/{a}/{b}/{c}"] = compare(elapsed(m, a, c), elapsed(m, b, c))

    def live_ns(mode, index):
        return [v[mode][index] for v in rounds]

    live = {m: {k: median(live_ns(m, i)) / n for i, k in
                enumerate(("total", "serve", "feedback"))} for m in ("eager", "deferred")}
    live.update(eager_over_deferred_total=compare(live_ns("eager", 0), live_ns("deferred", 0)),
                eager_over_deferred_serve=compare(live_ns("eager", 1), live_ns("deferred", 1)))
    costs = [v["primitives"] for v in rounds]
    micros = {k: median(v[k] / v["repeats"] for v in costs) / count for k, count in
              (("pick", t), ("update", t), ("build_bank", 1))}
    micros["route"] = {k: median(v["route"][k] / v["repeats"] for v in costs) / n
                       for k in costs[0]["route"]}
    micros["solve"] = median(r["fit"]["solve_ns"])
    return dict(rates=rates, pairs=pairs, granularity=granularity, live_ns_per_row=live,
                primitive_ns=micros)


if __name__ == "__main__":
    with open(sys.argv[1]) as handle:
        print(json.dumps(summarize(json.load(handle)), sort_keys=True, indent=2, allow_nan=False))
