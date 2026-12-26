from ..direct_flight.simulator import check
from ..direct_flight_credit.replay import COMMON
from .route import PATTERNS

FIELDS = ("cheap", "feasible", "scans", "transfers", "wire", "up", "down", "terminal",
          "switches", "delta", "net_10000", "raw_harmed", "net_harmed", "fee_only",
          "served_harmed", "worst_raw", "worst_net_640000", "worst_served_640000",
          "lost_vs_global1", "won_vs_global1")


def detail(path, private, one, served):
    b = path["wire"]-COMMON
    raw = [a-c for a, c in zip(path["groups"], private["groups"], strict=True)]
    net = [640000*v-b for v in raw]
    harmed = sum(v < 0 for v in net)
    negative = sum(v < 0 for v in raw)
    active = [v for v, active in zip(net, served, strict=True) if active]
    change = path["cheap"]-private["cheap"]
    lost = sum(u and not v for u, v in zip(one["outcomes"], path["outcomes"], strict=True))
    won = sum(v and not u for u, v in zip(one["outcomes"], path["outcomes"], strict=True))
    check(path["cheap"] == one["cheap"]-lost+won and change == sum(raw), "differences")
    record = {k: path[k] for k in FIELDS[:9]}
    record.update(delta=change, net_10000=10000*change-b, raw_harmed=negative, net_harmed=harmed,
                  fee_only=harmed-negative, served_harmed=sum(v < 0 for v in active),
                  worst_raw=min(raw), worst_net_640000=min(net), worst_served_640000=min(active),
                  lost_vs_global1=lost, won_vs_global1=won)
    return record


def assessment(records):
    selected = records[1:]
    check(len(selected) == 16, "16 assignments")
    gains, harms = {}, {}
    for name in ["private"]+[p+"_8" for p in PATTERNS if p != "adaptive"]:
        deltas = [r["adaptive_8"]["net_10000"]-r[name]["net_10000"] for r in selected]
        gains[name] = dict(sum_10000=sum(deltas), minimum=min(deltas), maximum=max(deltas),
                           positive=sum(n > 0 for n in deltas))
        if name != "private":
            harms[name] = sum(r["adaptive_8"]["net_harmed"]-r[name]["net_harmed"] for r in selected)
    passed = (all(g["sum_10000"] > 0 for g in gains.values()) and
              all(n <= 0 for n in harms.values()) and gains["private"]["minimum"] >= 0)
    strict = [r["global_8"]["lost_vs_global1"] == 0 and r["global_8"]["wire"] < r["global_1"]["wire"]
              for r in records]
    return dict(passed=passed, gains=gains, harm_change=harms,
                strict_retention=all(strict), retaining=sum(strict), opportunities=len(strict))


def summarize(records):
    selected = records[1:]
    summary = {}
    for key in records[0]:
        means, low, high = [], [], []
        for field in FIELDS:
            samples = [r[key][field] for r in selected]
            means.append(sum(samples)/len(samples))
            low.append(min(samples))
            high.append(max(samples))
        summary[key] = dict(mean=means, minimum=low, maximum=high)
    return summary
