"""Matched per-event projection on two retrospective workflow panels."""
from collections import defaultdict
from fractions import Fraction
import argparse
import json
import math
import numpy as np
from supplement import (GUARD, ROOT, RISK, PREV, STEM, WIDTH, hist, guard, read, sha,
                        sources, timeline, policy, need)
import verify_native as old_guard

Q = 1 << 24
DTYPES = ("fp32", "q24")
EXPERTS = ("four", "jeffreys", "sma4")
REPLAY = ROOT/"replay"


def supplement(name, replay=REPLAY):
    raw = bytes.fromhex((replay/(name+".hex")).read_text())
    meta = json.loads((replay/(name+".json")).read_bytes())
    need(meta["raw_sha256"] == sha(raw) and meta["fixture"] == guard.PIN and
         meta["name"] == name and meta["release"] == hist.RELEASE, "supplement source")
    need(meta["native"]["source_sha256"] == sha((STEM/"q24_renewal.hepta").read_bytes()), "kernel")
    if name != "four":
        m = STEM/"results"/name
        identity = json.loads((m/"manifest.json").read_bytes())
        need(meta["full_f32"] == identity["sha256"] and sha((m/"weights.npz").read_bytes())
             == meta["blob"], "parent")
        layers = {"0.5B":30, "1B":38}[name]
        need(meta["native"]["pairs"] == 5080*layers*WIDTH[name] and meta["targets"] == 2918,
             "physical pairs")
    else:
        need(meta["native"]["pairs"] == 1792 and meta["targets"] == 256, "filter pairs")
    x = np.frombuffer(raw, "<f8" if name == "four" else "<f4")
    need(len(x) == meta["targets"] and np.all((0 <= x) & (x <= 1)), "supplement coverage")
    return x


def experts(rows, tag, replay=REPLAY):
    warm = 4 if tag == "short" else 8
    obs, _, score = timeline(rows, warm)
    control = policy.controls(obs)
    jeff = 1.-control["jeffreys_transition"][score]
    sma = np.array([sum(row[t-4:t])/4 for row in rows for t in range(warm, len(row))])
    if tag == "short":
        four = supplement("four", replay)
    else:
        data = hist.arrays(read(RISK/"results/forecasts.npz", hist.RISK_PINS["results/forecasts.npz"]))
        need(np.array_equal(jeff, 1.-data["jeffreys_transition"]), "matched Jeffreys")
        four = 1.-data["burst"]
    return dict(four=four, jeffreys=jeff, sma4=sma)


def bounds(cost, kind):
    need(cost in (1, 5) and kind in DTYPES, "invalid preset")
    if kind == "q24":
        u = Q//2-1 if cost == 1 else 5*Q//6
        return u, u+1
    # First compute the exact alarm predicate, including the two different tie conventions.
    t = Fraction(cost, 1+cost)
    nearest = np.float32(float(t))
    alarm = Fraction(float(nearest)) < t if cost == 1 else Fraction(float(nearest)) <= t
    u = nearest if alarm else np.nextafter(nearest, np.float32(0))
    return u, np.nextafter(u, np.float32(1))


def encode(a, kind):
    need(kind in DTYPES and a.ndim == 1 and np.all((a >= 0) & (a <= 1)), "probabilities")
    if kind == "q24":
        return np.floor(a.astype(float)*Q+.5).astype("i8")
    return a.astype("<f4")


def decode(a, kind):
    need(kind in DTYPES and a.ndim == 1 and
         a.dtype == np.dtype("<f4" if kind == "fp32" else "i8"), "encoding type")
    p = a.astype(float)/(1 if kind == "fp32" else Q)
    need(np.all((p >= 0) & (p <= 1)), "invalid score")
    return p


def blend(p, aux, kind, full):
    need(type(full) is bool and p.shape == aux.shape, "mixture")
    decode(p, kind)
    decode(aux, kind)
    if full:
        return aux.copy()
    if kind == "fp32":
        return ((p.astype(float)+aux.astype(float))/2).astype("<f4")
    return (p+aux+1)//2


def project(p, q, kind, cost):
    a = hist.alerts(decode(p, kind), cost)
    need(q.shape == p.shape, "different lengths")
    decode(q, kind)
    u, v = bounds(cost, kind)
    result = np.where(a, np.minimum(q, u), np.maximum(q, v))
    need(np.array_equal(a, hist.alerts(decode(result, kind), cost)), "lost event")
    return result


def by_repo(values, spans):
    groups = defaultdict(list)
    at = 0
    for group, n in spans:
        groups[group].append(math.fsum(values[at:at+n])/n)
        at += n
    need(at == len(values) and len(groups) > 1, "grouping")
    return np.array([math.fsum(groups[g])/len(groups[g]) for g in range(len(groups))])


def sensitivity(delta):
    rest = (math.fsum(delta)-delta)/(len(delta)-1)
    return dict(delta=float(delta.mean()), repo_wins=int((delta < -1e-12).sum()),
                repo_losses=int((delta > 1e-12).sum()), ties=int((abs(delta) <= 1e-12).sum()),
                loo_range=[float(rest.min()), float(rest.max())], loo_wins=int((rest < -1e-12).sum()))


def audit(p, q, y, spans, cost):
    need(p.shape == q.shape == y.shape and set(y) == {0,1}, "pairing")
    alarms = hist.alerts(p, cost)
    choice = hist.alerts(q, cost)
    y = y.astype(float)
    base = by_repo((p-y)**2, spans)
    values = by_repo((q-y)**2, spans)
    sn = sensitivity(values-base)
    return dict(brier=float(values.mean()), event_brier=float(np.mean((q-y)**2)),
                mean_abs_difference=float(np.mean(abs(p-q))), changed=int((p != q).sum()),
                alarm_flips=int((alarms != choice).sum()), fp=int((choice & (y == 1)).sum()),
                fn=int((~choice & (y == 0)).sum()), added_misses=int((alarms & ~choice & (y == 0)).sum()),
                rescued=int((~alarms & choice & (y == 0)).sum()), by_repo=values.tolist(), **sn)


def cases(p, sides, kind, cost):
    yield "parent", p, None
    if kind == "fp32":
        blob = bytes.fromhex(json.loads(read(GUARD/"readouts.json",
            "596b4db842613af65e1fee62a28627f787514e1ca66007c3d2dc0d35dbcdf041"))["blobs"][
                "half" if cost == 1 else "five_sixths"])
        previous = guard.bound_readout(cost, blob, p)
    else:
        previous = old_guard.independent(p, cost)
    yield "guard", previous, None
    for method, raw in sides.items():
        side = encode(raw, kind)
        for full in (False,True):
            name = method+("_full" if full else "_half")
            q = blend(p, side, kind, full)
            yield "raw_"+name, q, None
            yield name, project(p, q, kind, cost), q


def panel(tag, records, rows, kind, names, replay=REPLAY):
    cost, spans, y, _ = records[tag, "0.1B"]
    sides = experts(rows[tag], tag, replay)
    table = {}
    for size in names:
        parent = records[tag, size][3] if (tag,size) in records else supplement(size, replay)
        p = encode(parent, kind)
        x = decode(p, kind)
        methods = {}
        for key, quantized, raw in cases(p, sides, kind, cost):
            estimate = decode(quantized, kind)
            result = audit(x, estimate, y, spans, cost)
            if not key.startswith("raw_"):
                need(result["alarm_flips"] == result["added_misses"] == 0, "protected decision")
            if raw is not None:
                result["projection_count"] = int((quantized != raw).sum())
                need(result["projection_count"] == methods["raw_"+key]["alarm_flips"], "minimal change")
            methods[key] = result
        paired = {}
        for mode in ("half","full"):
            key = "four_"+mode
            for rival in ("guard", "jeffreys_"+mode, "sma4_"+mode):
                paired[key+"_minus_"+rival] = sensitivity(
                    np.subtract(methods[key]["by_repo"], methods[rival]["by_repo"]))
        for expert in EXPERTS:
            paired[expert+"_full_minus_half"] = sensitivity(np.subtract(
                methods[expert+"_full"]["by_repo"], methods[expert+"_half"]["by_repo"]))
        table[size] = dict(input_sha256=sha(parent.astype("<f4").tobytes()),
                           original_to_encoded_alarm_flips=int((hist.alerts(x,cost) != hist.alerts(
                               parent.astype(float),cost)).sum()), methods=methods, paired=paired)
    return dict(cost=cost, repos=1+max(k for k,n in spans), streams=len(spans), targets=len(y),
                failures=int((y == 0).sum()), expert_f64={k:sha(v.astype("<f8").tobytes())
                    for k,v in sides.items()}, models=table)


def run(names=tuple(WIDTH), replay=REPLAY):
    rec, rows, doc = sources()
    modes = {kind:{tag:panel(tag, rec, rows, kind, names, replay) for tag in ("short", "long")}
             for kind in DTYPES}
    return dict(archive=doc["data_sha256"], study="retrospective paired readouts only",
                deployment=0, external_authority="DENY_ALL", target_count=3174,
                paired_parents=len(names)*3174, results=modes)


def table(doc, kind="fp32"):
    for tag, items in doc["results"][kind].items():
        for size, case in items["models"].items():
            print(kind,tag,size)
            for key, r in case["methods"].items():
                print(f"{key:22s} {r['brier']:.7f} {r['fp']:4d}/{r['fn']:3d} "
                      f"flips={r['alarm_flips']:3d} delta={r['delta']:+.6f} "
                      f"wlt={r['repo_wins']}/{r['repo_losses']}/{r['ties']} "
                      f"loo=[{r['loo_range'][0]:+.6f},{r['loo_range'][1]:+.6f}]")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--create", action="store_true")
    ap.add_argument("--partial", action="store_true")
    ap.add_argument("--replay", type=type(ROOT), default=REPLAY)
    a = ap.parse_args()
    if a.partial:
        table(run(("0.1B",), a.replay))
    else:
        doc = run(replay=a.replay)
        dest = ROOT/"RESULTS.json"
        if a.create:
            with dest.open("x") as f:
                print(json.dumps(doc, indent=2, allow_nan=False), file=f)
        need(doc == json.loads(dest.read_bytes()), "archived metrics")
        table(doc)
