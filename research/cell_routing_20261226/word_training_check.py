"""Reconcile the 18 cases with the C, software and first hardware replays."""
import json
from pathlib import Path
from statistics import median

from fp_trial import core
from fp_verify import timings
from sequence_trial import digest, need, package, pin
from word_route_check import audit
from word_training import WORD, ORDER, ORDERS, PAST, STRICT, QUAL

HERE = Path(__file__).resolve().parent
RESULT = "0f18da99cc0460fb157442148b1a7adafb081a8dc90350bb49e8292820ce5472"


def verify():
    route = audit()
    control = json.loads(pin(HERE/"sequence_strict.json", STRICT))
    qual = json.loads(pin(HERE/"sequence_qualify.json", QUAL))
    previous = json.loads(pin(HERE/"fp_trial.json", PAST))
    images = json.loads(pin(HERE/"word_images.json", WORD))["programs"]
    r = json.loads(pin(HERE/"word_training.json", RESULT))
    need(r["plan"] == route["plan"] == ORDER and r["strict"] == STRICT and r["images"] == WORD and
         r["prior"] == PAST and digest((HERE/"word_training.py").read_bytes()) == r["design"], "lineage")
    need(not any(r[k] for k in ("active", "stock", "settlement")), "experimental")
    need(r["hardware"] == control["image"] and r["legacy"] == images["sequence_legacy"]["image"] and
         r["wide"] == images["sequence"]["image"], "image")
    need(r["initial"] == previous["initial"] == [digest(package(x["dev"])) for x in control["initial"]],
         "initial")
    need(r["short"]["rejected"] == 28, "invalid")
    for a, b in zip(r["short"]["modes"], qual["strict"]["modes"], strict=True):
        need(all(a[k] == b[k] for k in ("state", "events", "length", "mode", "exact_scalar_state"))
             and a["errors"].keys() == b["errors"].keys()
             and all(row.keys() == b["errors"][k].keys() and all(0 <= v <= 1e-10 for v in row.values())
                     for k, row in a["errors"].items()), "smoke")
    ns = {k: [0]*6 for k in "ABC"}
    count = {k: [0]*6 for k in ns}
    gain = []
    for i, (row, base, old) in enumerate(zip(r["rows"], control["runs"], previous["rows"], strict=True)):
        need(row["index"] == i and row["order"] == ORDERS[i%6] == old["order"]
             and row["config"] == old["config"] == [base[k] for k in ("n", "seed", "mode")], "order")
        need(row["observed"] == old["observed"] == digest(package(core(base))), "trajectory")
        total = dict.fromkeys("ABC", 0)
        for j, (k, z) in enumerate(zip(row["order"], row["ns"], strict=True)):
            need(len(z) == 3 and all(type(t) is int and t > 0 for t in z), "clock")
            ns[k][j] += sum(z)
            count[k][j] += 1
            total[k] += sum(z)
        gain.append(total["B"]/total["C"])
    need(len(gain) == 18 and all(v == [6]*6 for v in count.values()), "coverage")
    once = {k: sum(v)/2 for k, v in ns.items()}
    return dict(plan=ORDER, record=RESULT, trajectories=len(gain), per_pass_ns=once,
                legacy_over_wide=once["B"]/once["C"], wide_over_c=once["C"]/once["A"],
                faster_cases=sum(g > 1 for g in gain), min_median_max=[min(gain), median(gain), max(gain)],
                slot_ns=ns, groups=timings(r["rows"]), active=False, settlement=False)


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True, separators=(",", ":"), allow_nan=False))
