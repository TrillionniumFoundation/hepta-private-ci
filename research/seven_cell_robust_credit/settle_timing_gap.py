"""Subtract entire measured coordinator intervals without double counting the B service."""
import json

from deferred_check import wire
from fremont_reference import recorded
from scale_audit import check
from settle_timing_report import MAX,ORDER,summary


def study():
    recomputed = summary(None)
    check(wire(recomputed)==wire(recorded("settle_timing_result.json")))
    result = {}
    for name in ORDER:
        groups = []
        for tag in ("first","reverse"):
            for line in recorded(f"settle_time_{tag}.json"):
                if line["variant"]!=name:
                    continue
                actor = line["actor"]
                for i,t in enumerate(actor["elapsed_ns"]):
                    both = sum(actor["exchange_ns"][2*i:2*i+2])
                    service = sum(line["judge"]["service_ns"][2*i:2*i+2])
                    check(0<service<=both<t)
                    if t>MAX:
                        groups.append([tag,line["mode"],i,t,service,both,t-both])
        check(len(groups)==32-recomputed["fixed"][name]["on_time"])
        result[name] = dict(misses=groups,still_late=sum(x[-1]>MAX for x in groups))
    return result


if __name__=="__main__":
    print(json.dumps(study(),indent=2,sort_keys=True))
