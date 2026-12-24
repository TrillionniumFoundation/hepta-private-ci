"""Cross-check the packed T4 actions against exact forward stopping probabilities."""
import json
import math
from pathlib import Path

from funding import HORIZONS,HITS,N,ensure

ROOT = Path(__file__).resolve().parent


def verify(dp,mc):
    ensure("T4" in mc["device"] and mc["seed"]==6122451 and mc["n"]==8192 and
           dp["device_table_sha256"]==mc["table"],"device and policy")
    n = mc["n"]
    err = []
    discrepancy = []
    max_read = max_adopt = 0.
    for num in HITS:
        for h in HORIZONS:
            observed = mc["results"][f"{num}_{h}"]
            exact = dp["grid"][f"9_{h}"]["by_hit_count"][str(num)]
            for k in ("forced","abandon","fixed"):
                x = observed[k]
                oracle = exact[k]
                paid = x["reads"]
                yes = x["adoptions"]
                ensure(0<=yes<=n and 0<=paid<=n*N,"device bounds")
                started = n if oracle["paid_reads"]>0 else 0
                reconstructed = (yes*h*(64*num/80-36)-4*paid-128*started)/n
                ensure(abs(reconstructed-x["mean"])<1e-8,"mean net reconstruction")
                delta = abs(oracle["net"]-x["mean"])
                err.append(delta)
                if x["se"]==0:
                    ensure(delta<1e-8,"constant arm")
                else:
                    discrepancy.append(delta/x["se"])
                max_read = max(max_read,abs(oracle["paid_reads"]-paid/n))
                max_adopt = max(max_adopt,abs(oracle["adopt"]-yes/n))
            for k in ("forced","fixed"):
                expected = observed["abandon"]["mean"]-observed[k]["mean"]
                ensure(abs(observed["minus_"+k][0]-expected)<1e-8,"paired mean")
    return dict(contrasts=len(err),paths_per_p=n,distinct_streams=n*len(HITS),
                max_absolute_net_discrepancy=max(err),max_net_discrepancy_in_mc_se=max(discrepancy),
                max_absolute_adoption_discrepancy=max_adopt,max_mean_draw_discrepancy=max_read,
                maximum_exact_rounding_gap=max(x["meta"]["max_value_error"] for x in dp["grid"].values()),
                maximum_adverse_probability=max(
                    x["by_hit_count"][str(n)][k]["adopt"] for x in dp["grid"].values()
                    for n in (28,40,45) for k in ("forced","abandon","fixed")))


if __name__=="__main__":
    print(json.dumps(verify(*(json.loads((ROOT/path).read_bytes())
                              for path in ("funding.json","fund_t4.json"))),indent=2,sort_keys=True))
