"""Deterministic replay of the paired costs, without the SDK or the worker."""
from collections import Counter
import json
from pathlib import Path


ROOT = Path(__file__).parent
MODES = tuple(m+t for t in ("3", "12") for m in "GZRCBU")
KINDS = ("common", "separate")


def read():
    x = json.loads((ROOT/"run.json").read_text())
    assert x["delay"] == [3, 12]
    x["panel"] = {}
    for k in KINDS:
        for label, batches in (("first", range(2)), ("middle", range(2, 4)), ("last", range(4, 6))):
            groups = json.loads((ROOT/(k+label+".json")).read_text())
            assert set(groups) == {f"{k}_{i}" for i in batches}
            x["panel"].update(groups)
    return x


def metrics(item, mode):
    (elapsed, frames, delivery, work, counts, process, pipe, groups, events) = item
    right, wrong, abstain, preparation, missed = work
    stats = Counter({"e_"+k: v for k, v in events.items() if k != "pair"})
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
    stats.update({"p_"+k: v for k, v in events.get("pair", {}).items()
                  if k not in ("peak", "cap", "whole")})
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


def worst(x, kind, code):
    found = Counter()
    for n in range(6):
        order, _, _, arms, _ = x["panel"][kind+"_"+str(n)]
        j = order.index(code)
        for arm in (arms[j], arms[-1-j]):
            a = arm[8]["pair"]
            for k in ("peak", "cap", "whole"):
                found[k] = max(found[k], a[k])
                found[k+"_over"] += a[k+"_over"]
    return found


if __name__ == "__main__":
    x = read()
    for group in KINDS:
        for code in MODES:
            print(group, code, dict(bill(x, group, code)))
            if code[0] in "CBU":
                print("prefix", worst(x, group, code))
        for t in ("3", "12"):
            for m, other in ("UB", "UR", "UG", "BR", "BG", "CR", "RG", "ZG"):
                print(group, m+t, other+t, compare(x, group, m+t, other+t))
