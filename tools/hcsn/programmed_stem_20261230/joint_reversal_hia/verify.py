"""Recompute exact gap fractions, error bounds and all timing aggregates offline."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import statistics

D = Path(__file__).resolve().parent


def check(v):
    if not v:
        raise ValueError("certificate")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(name):
    return json.loads((D/name).read_bytes())


def limits():
    # Exact 50-bit limbs with 10-bit transition weights and per-path carries.
    q = 1<<50
    check(1024*(q-1)+1023 < 1<<64)
    check(8*17*(q-1)+135<1<<64)
    for t in range(1,129):
        slots = 1+t//5
        check(2*1024**t < q**slots and slots<=26)
    check(32*8*1024**128 < q**26)
    for bits in (20,24,52):
        m = 1<<bits
        check(202*(m-1)>128*m and 1644*m<1<<64 and 4*819*m<1<<64)
        check(3*(m-1)//1024 > (1<<(bits-9)))
        check(F(128,1<<(bits-9))+F(16,m) < F(1,1<<(bits-17)))
    u = F(1,2**53)
    gamma = lambda k: k*u/(1-k*u)
    return 2*gamma(3*128)/(1-gamma(3*128))+gamma(16)


def records():
    exact, bounds = read("EXACT.json"),read("BOUNDS.json")
    check(exact["packet"]==bounds["packet"])
    check(bounds["original"]==sha((D/"EXACT.json").read_bytes()))
    check(exact["receipt"]["source"]==sha((D/"PST4.hia").read_bytes()))
    check(bounds["receipts"]["52"]["source"]==sha((D/"PST4_Q52.hia").read_bytes()))
    check(exact["rejected"]==10 and bounds["rejected"]==20 and exact["prefix_checks"]==128)
    check(len(exact["rows"])==len(bounds["rows"])==18)
    check(sum(a["rows"] for a in exact["rows"])==483712)
    f64 = limits()
    fields = ("positive","negative","neutral","static_pass","early_pass","late_pass",
              "magnitude_pass","ties","static_disagree","vote_disagree")
    total = {k:sum(a[k] for a in exact["rows"]) for k in fields}
    total["f64_bound"] = float(f64)
    total["min_gap"] = min(r["minimum_gap"] for r in exact["rows"])
    total["max_float_error"] = max(r["float_mass_error"] for r in exact["rows"])
    total["max_bits"] = max(r["max_path_bits"] for r in exact["rows"])
    for i,(a,b) in enumerate(zip(exact["rows"],bounds["rows"])):
        check(a["panel"]==b["panel"]==i-1 and a["rows"]==b["rows"])
        check(a["rows"]==a["positive"]+a["negative"]+a["neutral"])
        check(a["exact_word_errors"]==a["exact_trace_errors"]==0)
        g = F(int(a["nearest_numerator"]),int(a["nearest_denominator"]))
        check(g>f64 and float(g)==a["minimum_gap"] and 0<=a["nearest"]<a["rows"])
        check(a["float_mass_error"]<=float(f64)+2**-53)
        check(a["static_disagree"]==a["vote_disagree"]==0)
        for text,c in b["cases"].items():
            precision = int(text)
            q = c["errors"]
            z = F(int(q["max_numerator"]),int(q["max_denominator"]))
            check(float(z)==q["max_abs_mass"] and z < F(1,1<<(precision-17)))
            check(c["threshold"]==2**(17-precision))
            check(c["protected"]==a["vote"] and c["protected_disagree"]==0)
            check(c["vote_changed"]<=c["static_changed"]<=c["fallback"]<=b["rows"])
            if c["first"] is not None:
                check(c["first"]["redirect"])
    for bits in ("20","24","52"):
        rows = [r["cases"][bits] for r in bounds["rows"]]
        summary = {k:sum(r[k] for r in rows) for k in ("static_changed","vote_changed","fallback")}
        summary["error"] = max(r["errors"]["max_abs_mass"] for r in rows)
        total[bits] = summary
    return total


def times():
    data = read("TIMES.json")
    check(data["before"]["threads"]==data["after"]["threads"]==1)
    check(len(data["trials"])==21)
    for row in data["trials"]:
        for key, samples in row["wall_ns"].items():
            check(len(samples)==len(row["cpu_ns"][key])==(5 if row["rows"]>1 else 7))
            check(round(statistics.median(samples)/row["rows"]/row["group"]/1e3,4)==row["median_us"][key])
    batch = [r for r in data["trials"] if r["rows"]==384]
    check(len(batch)==18)
    by_metric = {k:round(sum(r["median_us"][k] for r in batch)/18,4) for k in batch[0]["median_us"]}
    print("18 equal panels us/row",by_metric)
    print("singletons",[(r["n"],r["median_us"]) for r in data["trials"] if r["rows"]==1])
    print("setup",data["setup_ns"],data["before"],data["after"])


if __name__=="__main__":
    print(json.dumps(records(),sort_keys=True))
    times()
