"""Recompute every paired count and the packet-only prices from aggregate public records."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path

from prefix import Q
from stream_owner import require

HERE = Path(__file__).resolve().parent
NAMES = ("L", "M", "B")
FIELDS = ("wrong", "brier_numerator", "ideal_bits", "decisions", "prepared", "payload", "frames")


def wire(report):
    return report["sent"]+report["received"]


def price_fixed(net_payload, fixed):
    # Strict net improvement on repeating the same framed workload with one registration.
    if net_payload <= 0:
        return dict(break_even=None, repetition_applicable=False)
    return dict(break_even=fixed//net_payload+1, repetition_applicable=True)


def summary(records):
    require(records["sdk"] == "0.28.0" and records["external_calls"] == 0, "offline")
    aggregation, charge, changes = {}, {}, {}
    for domain, group in records["domains"].items():
        primary = group["primary"]
        sample = Counter(primary["sample"])
        require(sample["served"]+sample["only_teaching"]+sample["empty"] == 12, "trial allocation")
        require(sample["deliveries"] == 11*sample["served"], "lost or duplicate package")
        require(sample["removed_prefix"] == 3*sample["served"], "old prefix receipt")
        for name in NAMES:
            met = primary["metrics"][name]
            require(met["decisions"] == sample["events"], "action count")
            for twin in ([name+"_plain", name+"_alt"] if name != "M" else [name+"_plain"]):
                require(all(met[k] == primary["metrics"][twin][k] for k in FIELDS), "receipt or counting mismatch")
            require(primary["training"][name+"_repeat"] == primary["training"][name+"_prefix"], "SDK repetition")
            require(primary["training"][name+"_prefix"]["windows"] == 12-sample["empty"], "prefix count")
            require(primary["native"][name+"_all"]["Learn_processes"]
                    == (8 if name=="L" else 16)+12-sample["empty"], "learning duplication")
        for name, values in primary["metrics"].items():
            aggregation.setdefault(name, Counter()).update(values)
        for name, values in primary["costs"].items():
            charge.setdefault(name, Counter()).update(values)
        for name, values in primary["paired"].items():
            changes.setdefault(name, Counter()).update(values)
        require(all(group["controls"]["evidence"].values()), "negative controls")
    labels = {}
    for name, row in aggregation.items():
        out = labels[name] = dict(row)
        if name != "host":
            data = charge["use_"+name]
            require(data["n"] == row["frames"] and wire(data) == 17*row["frames"] + row["payload"],
                    "packet accounting")
            out.update(business=wire(data))
        if row["decisions"] and name != "host":
            out["brier"] = float(Fraction(row["brier_numerator"], Q*Q*row["decisions"]))
    for key, row in changes.items():
        target, baseline = key.split("_")
        ref, new = labels[baseline], labels[target]
        require(row["corrected"]-row["lost"] == ref["wrong"]-new["wrong"], "binary difference")
        require(row["saved_bytes"] == ref["payload"]-new["payload"], "payload difference")
        require(row["fewer"]+row["equal"]+row["more"] == new["frames"], "paired frame count")
    for part in NAMES:
        row = labels[part]
        overhead = wire(charge["attach_"+part])+wire(charge["bind_"+part])
        saved = labels["L_packed"]["payload"]-row["payload"]
        row.update(registration=overhead, saved_direct=saved, net_direct=saved-overhead,
                   **price_fixed(saved, overhead))
    return dict(metrics=labels, paired=changes,
                envelopes={key: wire(value) for key, value in charge.items()})


if __name__ == "__main__":
    print(json.dumps(summary(json.loads((HERE/"results.json").read_text())), indent=2, sort_keys=True))
