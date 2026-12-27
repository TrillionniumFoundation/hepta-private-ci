"""Independent offline verifier. No SDK, production codec, or summary-curve code imported."""
from bisect import bisect_right
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import accumulate
import json
from pathlib import Path
import sys

from host.native_cell.utility.windows import window
from prefix import ACTIONS, DOMAINS, read, task_root
from stream_owner import require
from ..drift.panel import TEACHERS

ARMS = "UTESHX"
STAGES = ("early", "late", "repeat")


def roster(archive, domain):
    # Select by ordinal within each teacher before converting role blocks to the audit alphabet.
    found = {}
    order = None
    for t, name in enumerate(TEACHERS):
        tasks, items = read(archive, domain, name)
        require(order is None or order == tasks, "list")
        order = tasks
        buckets = defaultdict(list)
        for item in items:
            buckets[task_root(domain, item["task_id"])].append((item["trial"], item["messages"]))
        for i, key in enumerate(order):
            for j, (_, items) in enumerate(sorted(buckets[key])):
                if (j == 0 and t != i % 3) or (j > 0 and i < len(order)*2//3):
                    continue
                found[j, i, t] = items
    lookup = dict(zip(ACTIONS[domain], range(len(ACTIONS[domain]))))
    m = len(lookup)-1
    result = defaultdict(list)
    screened, active = defaultdict(Counter), defaultdict(Counter)
    for (j, i, t), items in sorted(found.items()):
        group = "repeat" if j else "early" if i < len(order)*2//3 else "late"
        a, s, codes = active[group], screened[group], []
        s["requested"] += 1
        batches = []
        s["pre_user"] += 0
        for item in items:
            if item["role"] == "user":
                batches.append([])
            if not batches:
                s["pre_user"] += 1
            else:
                batches[-1].append(item)
        for batch in batches:
            if window(batch) is None:
                s["dropped_windows"] += 1
                continue
            for turn in batch:
                if turn["role"] != "assistant":
                    continue
                calls = turn.get("tool_calls") or []
                if not calls:
                    codes.append(0)
                    continue
                for k, call in enumerate(calls):
                    value = lookup[call["name"]]
                    require(value > 0, "catalog")
                    codes.append(value+(m if k else 0))
                a["batches"] += 1
                a["parallel"] += int(len(calls) > 1)
            a["windows"] += 1
        if codes:
            require(codes[-1] == 0, "reply")
            a.update(deliveries=1, calls=len(codes)-codes.count(0))
            result[group].append(tuple(codes[:-1]))
        else:
            s["empty"] += 1
    return m, result, active, screened


def digits(history, xs, m, default):
    """Accumulate exact rational endpoints, search representable byte points from zero up."""
    u, pairs = history[0].copy(), history[1].copy()
    previous = None
    left, right = Fraction(0), Fraction(1)
    n, groups = 0, 0
    prior = [32*m]+[31]*m+[1]*m
    for x in xs:
        weights = prior[:]
        if not default:
            back = [v*4+64*m*u[y] for y, v in enumerate(prior)]
            total = sum(back)
            weights = [v*4+total*pairs[previous, y] for y, v in enumerate(back)]
        if n in (0, 16):
            weights = weights[:m+1]
        if groups == 64:
            for i in range(m):
                weights[1+i] = 0
        require(weights[x] > 0, "grammar")
        unit = (right-left)/sum(weights)
        left += sum(weights[:x])*unit
        right = left+weights[x]*unit
        u[x] += 1
        pairs[previous, x] += 1
        previous = x
        if not x:
            n, groups = 0, 0
        elif x > m:
            n += 1
        else:
            n = 1
            groups += 1
    k = 0
    while (-(-left.numerator//left.denominator))*right.denominator >= right.numerator:
        left *= 256
        right *= 256
        k += 1
    return k, (u, pairs)


def inspect(arm, m, records, service):
    costs = service["legs"]
    expected = defaultdict(lambda: [0, 0, 0])

    def leg(name, ask, reply):
        row = expected[name]
        row[0] += 1
        row[1] += ask+4
        row[2] += reply+4

    learn = arm in "SHX"
    size = costs["setup_receiver"][1]-4
    for suffix in ("receiver", "review"):
        leg("setup_"+suffix, size, 1)
        if learn:
            for key in ("probe_grant", "probe_reuse", "grant"):
                leg(key+"_"+suffix, 98, 1)
            for key in ("retire", "probe_expired"):
                leg(key+"_"+suffix, 1, 1)
        for key in ("close", "probe_closed"):
            leg(key+"_"+suffix, 1, 1)
    fixed = 2*(size+9)+20+int(learn)*234
    require(service["fixed"] == fixed, "registration")
    history, fees, stats = (Counter(), Counter()), [], Counter()
    learned = 0
    sections = {}
    for stage in STAGES:
        if arm == "X" and stage == "repeat":
            history = (Counter(), Counter())
        ordinal = len(fees)
        for j, xs in enumerate(records[stage]):
            boundary = j == 0 and bool(fees)
            if boundary:
                for suffix in ("receiver", "review"):
                    leg(stage+"_boundary_"+suffix, 4, 1)
            raw = ((2*m+1)**len(xs)-1).bit_length()
            width = (raw+7)//8
            if arm == "U":
                code = width
            else:
                code, after = digits(history, xs, m, arm == "T")
            if not learn or (arm == "X" and stage == "repeat") or (arm == "S" and stage != "early"):
                flag = 3
            else:
                flag = (len(fees) % 3) if arm == "X" else 0
            if flag == 0:
                learned += 1
                history = after
            stats[stage+"_flag"+str(flag)] += 1
            stats[stage+"_payload"] += code
            ask, answer = 6+code, 2*(m+3)+width
            leg(stage+"_data_receiver", 1+ask, answer)
            leg(stage+"_data_review", 1+ask+answer, 3)
            leg(stage+"_confirm_receiver", 3, 3)
            leg("probe_duplicate_receiver" if fees else "retry_receiver", 1+ask, answer)
            if not fees:
                for _ in range(2):
                    leg("probe_invalid_receiver", 1+ask, 1)
                leg("probe_report_review", 1+ask+answer, 1)
            fees.append(2*(ask+answer)+35+26*int(boundary)+(ask+answer+9 if not fees else 0))
        sections[stage] = sum(fees[ordinal:])
    require(stats == service["stats"] and learned == service["learned"], "updates")
    require(dict(expected) == {k: v[:3] for k, v in costs.items()}, "crossings")
    probes = sum(b+c for k, (_, b, c) in expected.items() if k.startswith("probe"))
    total = sum(b+c for _, b, c in expected.values())
    require(fixed+sum(fees)+probes == total, "wire closure")
    return [fixed+x for x in accumulate(fees)], dict(stages=sections, probes=probes, all_bytes=total)


def curves(h, other):
    through = max(h[-1], other[-1])
    gaps = [bisect_right(h, price)-bisect_right(other, price) for price in range(through+1)]
    return dict(win=sum(v > 0 for v in gaps), tie=gaps.count(0), loss=sum(v < 0 for v in gaps),
                best=max(gaps), worst=min(gaps), through=through)


def audit(archive, domain, result):
    m, records, active, screened = roster(archive, domain)
    require(screened == result["screen"], "coverage")
    stages, totals, prices = {}, {}, {}
    for stage in STAGES:
        summary = dict(result["stats"][stage])
        require(summary.pop("sdk_ns") > 0 and summary == active[stage], "SDK event totals")
        stages[stage] = summary["deliveries"]
    for k in ARMS:
        prices[k], totals[k] = inspect(k, m, records, result["services"][k])
    primary = stages["early"]+stages["late"]
    require(prices["S"][:stages["early"]] == prices["H"][:stages["early"]], "frozen prefix")
    gaps = {}
    for label, stop, hard in (("distinct", primary, 4096), ("combined", None, 16384)):
        p = result["prices"][label]
        require(p["budget"] == hard, "declared budget")
        h = prices["H"][:stop]
        gaps[label] = {}
        for mode in ARMS:
            cost = prices[mode][:stop]
            require(cost[-1] == p["paid"][mode] and bisect_right(cost, hard) == p["capacity"][mode],
                    "total / coverage")
            if mode == "H":
                continue
            require(curves(h, cost) == p["versus"][mode], "exact sweep")
            savings = [a-b for a, b in zip(cost, h, strict=True)]
            first = next((i for i, x in enumerate(savings, 1) if x > 0), None)
            start = max((i for i, x in enumerate(savings, 1) if x <= 0), default=0)+1
            gaps[label][mode] = dict(first_gain=first, sustained=start if start <= len(h) else None,
                                     savings=savings[-1], min=min(savings), max=max(savings))
    return dict(tasks=primary, repeated=stages["repeat"], totals=totals, h_over=gaps)


def run(archive):
    result = json.loads(Path(__file__).with_name("results.json").read_bytes())
    data = {k: audit(archive, k, result["runs"][k]) for k in DOMAINS}
    require(sum(x["repeated"] for x in data.values()) == 495, "historical comparison")
    return data


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), separators=(",", ":"), sort_keys=True))
