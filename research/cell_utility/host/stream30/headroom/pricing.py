"""Read the aggregate clocks and reproduce all quoted deployment costs, SDK-free."""
from collections import Counter
import json
from pathlib import Path


ROOT = Path(__file__).parent
PATHS = "GZPLHOFVADN"
MODES = tuple(p+str(k) for k in range(6) for p in PATHS)
KINDS = ("common", "separate")
BATCHES = ("alpha", "beta", "gamma", "delta", "epsilon", "zeta")


def unpack(record):
    # Shared lists of names keep each numeric measurement legible without repeating keys.
    columns = record["columns"]

    def expand(item):
        if isinstance(item, list):
            return [expand(x) for x in item]
        if isinstance(item, dict):
            assert set(item) == {"c", "v"}
            names = columns[item["c"]]
            assert len(set(names)) == len(names)
            return dict(zip(names, (expand(v) for v in item["v"]), strict=True))
        return item

    return [record["order"], record["first"], record["last"],
            [expand(row) for row in record["trials"]], record["common"]]


def read(kind):
    assert kind in KINDS
    x = json.loads((ROOT/(kind+".json")).read_text())
    assert x["delay"] == [3, 5, 12] and x["group"] == kind
    x["panel"] = {}
    for i, label in enumerate(BATCHES):
        x["panel"][kind+"_"+str(i)] = unpack(json.loads((ROOT/(kind+label+".json")).read_text()))
    return x


def metrics(item, mode):
    (elapsed, frames, delivery, work, counts, process, pipe, groups, events) = item
    right, wrong, abstain, preparation, missed = work
    stats = Counter({"e_"+k: v for k, v in events.items() if k not in ("versions", "window")})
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


PAIRS = ("HP", "HF", "HO", "HD", "HG", "OL", "OV", "ON", "PG", "LG", "OG", "FG", "VG", "AG", "DG", "NG", "ZG")


def scheduled(x, kind, path, *, direction=None, drop=None):
    # One equally weighted 144-call deployment, as if a single schedule had run.
    y = Counter()
    for j in range(6):
        for code, value in bill(x, kind, path+str(j), direction=direction, drop=drop).items():
            y[code] += value/6
    return y


def clocks(x, kind, path, reference):
    def cost(**opts):
        row = scheduled(x, kind, path, **opts)
        row.subtract(scheduled(x, kind, reference, **opts))
        return row
    base = cost()
    turns = [cost(direction=d) for d in (0, 1)]
    batches = [cost(drop=i) for i in range(6)]
    return {k: [base[k], *[p[k] for p in turns], *[p[k] for p in batches]]
            for k in ("receipt", "service", "wall", "cpu", "bytes")}


def windows(x, kind, path):
    # Repeats only. Each of the 6 schedules x 12 versions x 2 orders has two of each age.
    output = [[0]*10 for _ in range(3)]
    for batch in range(6):
        order, _, _, arms, _ = x["panel"][kind+"_"+str(batch)]
        for code, item in zip(order+order[::-1], arms, strict=True):
            if code[0] == path:
                for d, row in enumerate(item[8].get("window", [])):
                    for k, n in enumerate(row):
                        output[d][k] += n
    return output


def paired_arms(x, a, b):
    signs = [0]*3
    spans = []
    version = [0, 0]
    wins = [0, 0]
    for order, _, _, arms, _ in x["panel"].values():
        for code in range(6):
            for direction in (0, 1):
                def selected(path):
                    j = order.index(path+str(code))
                    return arms[-1-j if direction else j]
                first, last = selected(a), selected(b)
                delta = 0
                for i in (0, 1):
                    value = first[8]["versions"][i][2]-last[8]["versions"][i][2]
                    version[i] += value
                    delta += value
                spans.append(delta)
                signs[1+(delta > 0)-(delta < 0)] += 1
                wins[0] += first[0][0] < last[0][0]
                wins[1] += first[0][1]+first[5]["cpu"] < last[0][1]+last[5]["cpu"]
    return [a+b, signs, [min(spans), max(spans)], version, wins]


DETAILS = ("HP", "DA", "HF", "HO", "HD", "OL", "OV", "ON")


if __name__ == "__main__":
    for group in KINDS:
        data = read(group)
        for method in PATHS:
            print(group, method, windows(data, group, method), dict(scheduled(data, group, method)))
            for n in range(6):
                code = method+str(n)
                print(code, *[periods(data, group, code, d) for d in (None, 0, 1)])
        for ours, other in PAIRS:
            print(group, ours, other, clocks(data, group, ours, other))
        for ours, other in DETAILS:
            print(group, paired_arms(data, ours, other))
