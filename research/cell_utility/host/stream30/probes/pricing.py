"""Deterministic replay of the paired costs, without the SDK or the worker."""
from collections import Counter
import json
from pathlib import Path


ROOT = Path(__file__).parent
MODES = tuple(m+t for t in ("3", "5", "12") for m in "GZUFTLPNA")
KINDS = ("common", "separate")


def read():
    x = json.loads((ROOT/"run.json").read_text())
    assert x["delay"] == [3, 5, 12]
    x["panel"] = {}
    for k in KINDS:
        for i, label in enumerate(("alpha", "beta", "gamma", "delta", "epsilon", "zeta")):
            groups = json.loads((ROOT/(k+label+".json")).read_text())
            assert set(groups) == {f"{k}_{i}"}
            x["panel"].update(groups)
    return x


def metrics(item, mode):
    (elapsed, frames, delivery, work, counts, process, pipe, groups, events) = item
    right, wrong, abstain, preparation, missed = work
    stats = Counter({"e_"+k: v for k, v in events.items() if k != "versions"})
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


def diff(x, kind, code, baseline="G3", **kwargs):
    a = bill(x, kind, code, **kwargs)
    a.subtract(bill(x, kind, baseline, **kwargs))
    return a


def compare(x, kind, code, baseline="G3"):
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


def periods(x, kind, mode, direction=None):
    periods = []
    for i in range(6):
        order, _, _, arms, _ = x["panel"][f"{kind}_{i}"]
        j = order.index(mode)
        for d in ([0, 1] if direction is None else [direction]):
            arm = arms[j if d == 0 else -1-j]
            periods.extend(arm[8].get("versions", [[0]*8]*2))
    usage = [v-h for s, v, h, *_ in periods]
    assert len(periods) == (24 if direction is None else 12)
    return dict(segments=len(periods), sent=sum(z[0] for z in periods),
                scans=sum(z[1] for z in periods), used=sum(z[2] for z in periods),
                approved=sum(z[3] for z in periods), peak=max(z[4] for z in periods),
                stopped=sum(z[5] for z in periods), denied=sum(z[6] for z in periods),
                floor=sum(z[7] for z in periods), extra=sum(usage), worst=max(usage),
                at_two=usage.count(2), over_two=sum(x > 2 for x in usage))


PAIRS = ("TU", "TF", "TG", "PL", "PT", "PA", "PG", "LN", "UG", "LG", "NG", "AG", "FG", "ZG")


if __name__ == "__main__":
    x = read()
    for group in KINDS:
        for code in MODES:
            print(group, code, dict(bill(x, group, code)))
            print("periods", *[periods(x, group, code, d) for d in (None, 0, 1)])
        for t in ("3", "5", "12"):
            for m, other in PAIRS:
                print(group, m+t, other+t, compare(x, group, m+t, other+t))
