"""Run only after the selective record has been frozen."""
from itertools import permutations
import json
from math import factorial

from ..direct_flight.simulator import check, digest, encode
from ..direct_flight_credit.run import HERE as PRIOR, lock as prior_lock
from .run import HERE, lock


def all_orders(values):
    nums = [0]*8
    for perm in permutations(range(8)):
        s = 0
        for i in perm:
            previous = values[s]
            s += 1 << i
            nums[i] += values[s]-previous
    check(sum(nums) == factorial(8)*(values[-1]-values[0]), "sum")
    return nums


def verify():
    selective = json.loads((HERE/"audit.json").read_bytes())
    original = json.loads((PRIOR/"results.json").read_bytes())
    check(selective["source"] == lock() and original["source"] == prior_lock(), "locks")
    run, old = selective["result"], original["analysis"]
    data = run["data"]
    hidden = set()
    for row, observed in zip(data, old["true"]+[old["private"]], strict=True):
        lower = row[0]
        check(lower <= observed[0] <= lower+run["unresolved"], "absolute interval")
        hidden.add(observed[0]-lower)
        check(row[1:] == observed[1:5]+observed[6:], "feasibility, scans, costs, choices and groups")
    check(len(data) == 257 and len(hidden) == 1, "same unknown offset for every column")
    credit = {}
    for k in (0, 1, 10):
        diffs = [10000*(r[0]-data[0][0])-k*(r[3]-data[0][3]) for r in data[:256]]
        nums = all_orders(diffs)
        reference = old["rates"][str(k)]["actual"]
        check(nums == [p["numerator"] for p in reference["players"]], "exact numerators")
        credit[str(k)] = nums
    extra = run["extra"]["all"]
    all_calls = sum(run[k]["calls"] for k in ("setup", "serving"))+extra["calls"]
    all_scans = sum(run[k]["scans"] for k in ("setup", "serving"))+extra["scans"]
    spent = original["evaluator"]
    passed = all(row["all"]["1"]["net_10000"] > 0 for row in run["audited"].values())
    return dict(selective=digest(selective), independent=digest(original), paths=len(data),
                exact_numerators=credit, revealed_common_offset=hidden.pop(),
                calls=all_calls, scans=all_scans, saved_calls=spent["calls"]-all_calls,
                saved_scans=spent["scans"]-all_scans, extra_fraction=extra["calls"]/4608,
                exact=True, passed=passed)


if __name__ == "__main__":
    print(encode(verify()).decode())
