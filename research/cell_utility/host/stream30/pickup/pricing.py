"""Deterministic replay of the paired costs, without the SDK or the worker."""
from collections import Counter
import json
from pathlib import Path


ROOT = Path(__file__).parent
MODES = ("GS", "GF", "US", "HES", "HEJ", "HEF", "QMS", "QMJ", "QMF")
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


def metrics(item):
    (elapsed, frames, delivery, work, counts, process, pipe, groups) = item
    right, wrong, abstain, preparation, missed = work
    stats = Counter()
    for label, data in groups.items():
        stats[label] = data["count"]
        for key in ("wake", "ready", "receipt", "before", "start", "dispatch", "transport",
                    "resume", "function", "tail", "drain", "after", "post", "early", "arrival"):
            stats[key] += data[key]
    assert stats["function"] == elapsed[2]
    stats.update(parked=counts.get("parked", 0), during_wait=counts.get("during_wait", 0),
                 wall=elapsed[0], host=elapsed[1], service=elapsed[2],
                 child=process["cpu"], cpu=elapsed[1]+process["cpu"],
                 channel=frames[1]+frames[2], pipe=pipe["sent"]+pipe["read"],
                 scans=sum(counts.get(k, 0) for k in ("warm", "lazy", "direct"))+right+wrong,
                 candidates=right+wrong, correct=right, misses=wrong, spec_ns=preparation,
                 confirmations=delivery[5] if delivery else 0,
                 bytes=frames[1]+frames[2]+pipe["sent"]+pipe["read"])
    for key in ("launch", "source", "open", "arm", "epoch", "table", "claim", "close_full"):
        stats["process_"+key] = process.get(key, 0)
    return stats


def bill(x, kind, code, direction=None, drop=None):
    # One six-batch deployment. Each order gets exactly one common teaching charge if needed.
    out = Counter()
    st = x["stages"]
    for i in range(6):
        if i == drop:
            continue
        order, pre, post, arms = x["panel"][f"{kind}_{i}"]
        j = order.index(code)
        choices = (arms[j], arms[-1-j])
        selected = choices if direction is None else (choices[direction],)
        for arm in selected:
            for name, value in metrics(arm).items():
                out[name] += value/len(selected)
        for j, name in enumerate(("wall", "cpu")):
            out[name] += (pre[j]+post[j])/len(arms)
            for key in (f"source_{i}", f"tools_{i}", f"oracle_{kind}{i}"):
                out[name] += st[key][name]
    for name in ("wall", "cpu"):
        out[name] += st["start"][name]+st["stop"][name]
        if code[0] == "H":
            out[name] += x["teacher"][name]
    if code[0] == "H":
        extra = sum(a[1]+a[2] for a in x["teacher"]["messages"].values())
        out["bytes"] += extra
        out["channel"] += extra
    return out


def diff(x, kind, code, baseline="GS", **kwargs):
    a = bill(x, kind, code, **kwargs)
    a.subtract(bill(x, kind, baseline, **kwargs))
    return a


def compare(x, kind, code, baseline="GS"):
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


if __name__ == "__main__":
    data = read()
    for group in KINDS:
        for mode in MODES:
            print(group, mode, dict(bill(data, group, mode)))
            if mode != "GS":
                print(compare(data, group, mode))
        for model in ("HE", "QM"):
            for first, second in ("FS", "JS", "FJ"):
                print(model, first, second, compare(data, group, model+first, model+second))
