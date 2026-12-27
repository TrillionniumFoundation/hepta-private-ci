"""Deterministic replay of the paired costs, without the SDK or the worker."""
from collections import Counter
import json
from pathlib import Path


ROOT = Path(__file__).parent
MODES = tuple("GZRQKAP")
KINDS = ("common", "separate")


def read():
    x = json.loads((ROOT/"run.json").read_text())
    assert x["delay"] == 12
    x["panel"] = {}
    for k in KINDS:
        for label, batches in (("first", range(3)), ("last", range(3, 6))):
            groups = json.loads((ROOT/(k+label+".json")).read_text())
            assert set(groups) == {f"{k}_{i}" for i in batches}
            x["panel"].update(groups)
    return x


def metrics(item, mode):
    (elapsed, frames, delivery, work, counts, process, pipe, groups) = item
    right, wrong, abstain, preparation, missed = work
    stats = Counter()
    for label, data in groups.items():
        stats[label] = data["count"]
        for key in ("wake", "ready", "receipt", "before", "start", "dispatch", "transport",
                    "resume", "function", "tail", "drain", "after", "post", "early", "arrival"):
            stats[key] += data[key]
    assert stats["function"] == elapsed[2]
    stats.update(vectors=counts.get("vectors", 0), vector_ns=counts.get("vector_ns", 0),
                 vector_cpu=counts.get("vector_cpu", 0), vector_late=counts.get("vector_late", 0),
                 skipped=counts.get("skipped", 0), vector_drain=counts.get("drain_ns", 0),
                 direct_ns=counts.get("direct_ns", 0), parked=counts.get("parked", 0), during_wait=counts.get("during_wait", 0),
                 wall=elapsed[0], host=elapsed[1], service=elapsed[2],
                 child=process["cpu"], cpu=elapsed[1]+process["cpu"],
                 channel=frames[1]+frames[2], pipe=pipe["sent"]+pipe["read"],
                 scans=counts.get("direct", 0)+counts.get("vectors", 0),
                 candidates=right+wrong, correct=right, misses=wrong, spec_ns=preparation,
                 confirmations=delivery[5] if delivery else 0,
                 bytes=frames[1]+frames[2]+pipe["sent"]+pipe["read"])
    for key in ("begin", "arm", "epoch", "table", "claim", "end"):
        stats["process_"+key] = process.get(key, 0)
    return stats


def bill(x, kind, code, direction=None, drop=None):
    # One six-batch deployment. Teaching is isolated to withdrawal controls.
    out = Counter()
    st = x["stages"]
    for i in range(6):
        if i == drop:
            continue
        order, pre, post, arms, common = x["panel"][f"{kind}_{i}"]
        j = order.index(code)
        choices = (arms[j], arms[-1-j])
        selected = choices if direction is None else (choices[direction],)
        for arm in selected:
            for name, value in metrics(arm, code).items():
                out[name] += value/len(selected)
        opened, stopped, usage, traffic = common
        shared_cpu = usage["cpu"]-sum(a[5]["cpu"] for a in arms)
        shared_bytes = sum(traffic[k]-sum(a[6][k] for a in arms) for k in ("sent", "read"))
        assert shared_cpu >= 0 and shared_bytes > 0
        out.update(boot=opened["wall"]+stopped["wall"], common_cpu=shared_cpu,
                   cpu=shared_cpu, pipe=shared_bytes, bytes=shared_bytes, common_bytes=shared_bytes)
        for j, name in enumerate(("wall", "cpu")):
            out[name] += (pre[j]+post[j])/len(arms)+opened[name]+stopped[name]
            for key in (f"source_{i}", f"tools_{i}", f"oracle_{kind}{i}"):
                out[name] += st[key][name]
    for name in ("wall", "cpu"):
        out[name] += st["start"][name]+st["stop"][name]
    return out


def diff(x, kind, code, baseline="G", **kwargs):
    a = bill(x, kind, code, **kwargs)
    a.subtract(bill(x, kind, baseline, **kwargs))
    return a


def compare(x, kind, code, baseline="G"):
    main = diff(x, kind, code, baseline)
    direction = [diff(x, kind, code, baseline, direction=i) for i in range(2)]
    leave = [diff(x, kind, code, baseline, drop=i) for i in range(6)]
    out = {}
    for name in ("ready", "receipt", "service", "drain", "after", "wall", "cpu"):
        direct = [row[name] for row in direction]
        assert abs(sum(direct)/2-main[name]) < .01
        dropped = [row[name] for row in leave]
        out[name] = dict(delta=main[name], both=direct, omit=dropped,
                         batches=[main[name]-d for d in dropped])
    return out


def price_regions(x, value=1, byte_cost=0, metric="receipt", **kwargs):
    """Observed mean cost as a function of the joint-script mixture weight."""
    if value < 0 or byte_cost < 0 or metric not in ("receipt", "service", "wall"):
        raise ValueError("prices")
    lines = {}
    for mode in MODES:
        line = []
        for kind in KINDS:
            t = bill(x, kind, mode, **kwargs)
            line.append((t["cpu"]+value*t[metric])/1e6+byte_cost*t["bytes"])
        lines[mode] = line
    regions = {}
    for mode, (common, separate) in lines.items():
        lo, hi = 0., 1.
        for a, b in lines.values():
            # (separate-b) + p*((common-a)-(separate-b)) <= 0
            base = separate-b
            slope = (common-a)-base
            if slope < 0:
                lo = max(lo, -base/slope)
            elif slope > 0:
                hi = min(hi, -base/slope)
            elif base > 0:
                lo, hi = 1., 0.
        if lo <= hi:
            regions[mode] = [lo, hi]
    return regions


def sensitivity(x, value=1, byte_cost=0, metric="receipt"):
    def one(**kwargs):
        return price_regions(x, value, byte_cost, metric, **kwargs)
    regions = [one(), one(direction=0), one(direction=1)]+[one(drop=i) for i in range(6)]
    stable = {}
    for m in MODES:
        if all(m in row for row in regions):
            lo = max(row[m][0] for row in regions)
            hi = min(row[m][1] for row in regions)
            if lo <= hi:
                stable[m] = [lo, hi]
    return dict(pooled=regions[0], first=regions[1], reverse=regions[2],
                omit=regions[3:], all=stable)


if __name__ == "__main__":
    data = read()
    for group in KINDS:
        for mode in MODES:
            print(group, mode, dict(bill(data, group, mode)))
            if mode != "G":
                print(compare(data, group, mode))
        for code in "KAP":
            for other in "RQZ":
                print(code, other, compare(data, group, code, other))
        print("P", "K", compare(data, group, "P", "K"))
    for price in (0, 1, 2):
        print(price, sensitivity(data, price))
