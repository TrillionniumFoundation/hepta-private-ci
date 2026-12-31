"""One saved-only shadow classification of 72 already-executed old trials.
No Torch/candidate imports, sqrt, implicit root, model replay, or parameter update.
"""
from fractions import Fraction as Q
import argparse
import hashlib
import json
from pathlib import Path
import math
import os
import traceback
import sys

PINS = {
    "RESULT.original.json": (391831, "d0ee406e8cf6815687c17364471b66a2acc812c700e134a5f590fa4dcb9dc080"),
    "EVENTS.000.jsonl": (2097135, "1c6ffd96aa47aed0a3d112f0b04f44f3a848d890ef2e21785e4a4cea894154d6"),
    "EVENTS.001.jsonl": (2095738, "bdf132d8ed5f17959799e0249311db88cdb95931570067e62ccbc8d6ec29098f"),
    "EVENTS.002.jsonl": (2096246, "f7c695b546241537173bcb9ed8167def20cf26c3e632be8e2d6220e9f9975bf9"),
    "EVENTS.003.jsonl": (1249473, "f6349810412079f222165f3d1bc34bf22b0b16adb838ad13e6b1fdb0979d66e8"),
}
ARMS = ("original_mean", "original_ndu", "context_mean", "context_ndu")


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def unique(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate JSON key")
        d[k] = v
    return d


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite " + value)))


def lift(x):
    if type(x) is not float or not math.isfinite(x):
        raise ValueError("saved finite binary64 loss/gain")
    return Q.from_float(x)


def means(content):
    out = {}
    for kind in ("image", "speech"):
        values = content[kind]["per_example_mse"]
        if len(values) != 64:
            raise ValueError("fixed 64 MSE leaves per modality")
        ys = list(map(lift, values))
        if any(v < 0 for v in ys):
            raise ValueError("nonnegative MSE")
        out[kind] = sum(ys, Q(0)) / 64
    return out


def rat(x):
    return [str(x.numerator), str(x.denominator)]


def qualify(raw):
    report = parse(raw["RESULT.original.json"])
    events, locations = [], {}
    for name in PINS:
        if not name.startswith("EVENTS."):
            continue
        for line_number, line in enumerate(raw[name].splitlines(), 1):
            event = parse(line)
            if event["index"] != len(events):
                raise ValueError("complete ordered original journal")
            locations[event["index"]] = {"file": name, "line": line_number}
            events.append(event)
    if len(events) != 5513:
        raise ValueError("original journal row count")
    forwards = {e["payload"]["label"]: e for e in events
                if e["phase"] == "full_distribution.forward_complete"}
    directions = {e["payload"]["label"]: e for e in events
                  if e["phase"] == "optimizer.direction"}
    decisions = [e for e in events if e["phase"] == "optimizer.trial_decision"]
    if len(forwards) != 112 or len(directions) != 24 or len(decisions) != 72:
        raise ValueError("complete original phase counts")
    b = [x for x in report["baselines"]["rows"]
         if x["name"] == "mean_image_silence" and x["split"] == "train"]
    if len(b) != 1:
        raise ValueError("one actual train baseline")
    thresholds = means(b[0]["content"])
    original = {}
    for arm in report["arms"]:
        for update in arm["updates"]:
            label = arm["arm"] + ".update." + str(update["step"])
            original[label] = update
    if tuple(a["arm"] for a in report["arms"]) != ARMS or len(original) != 24:
        raise ValueError("four original arms and 24 updates")
    rows, by_step, grouped = [], {}, {}
    for event in decisions:
        d = event["payload"]
        label, trial = d["label"], d["trial"]
        first = forwards[label + ".first"]
        candidate = forwards[label + ".trial." + str(trial)]
        f, c = first["payload"], candidate["payload"]
        if (f["split"] != "train" or c["split"] != "train"
                or f["atoms"] != 128 or c["atoms"] != 128
                or f["chunks"] != 16 or c["chunks"] != 16
                or len(f["continuation"]) != 128 or len(c["continuation"]) != 128):
            raise ValueError("fixed complete observed train law")
        if (d["generation"] != c["generation"]
                or directions[label]["payload"]["generation"] != f["generation"]):
            raise ValueError("same actual candidate/base generation")
        original_trial = original[label]["trials"][trial]
        if {k: v for k, v in d.items() if k != "label"} != original_trial:
            raise ValueError("original RESULT/journal decision differs")
        old_m, new_m = means(f), means(c)
        global_flag = lift(d["observed_F_gain"]) >= lift(d["required_F_gain"])
        if global_flag is not d["accepted"]:
            raise ValueError("recorded original machine F gate disagrees")
        relative = {k: new_m[k] <= old_m[k] for k in old_m}
        absolute = {k: new_m[k] <= thresholds[k] for k in old_m}
        incumbent_feasible = {k: old_m[k] <= thresholds[k] for k in old_m}
        row = {
            "label": label, "trial": trial,
            "old_generation": f["generation"], "candidate_generation": c["generation"],
            "source_locations": {"first": locations[first["index"]],
                "candidate": locations[candidate["index"]], "decision": locations[event["index"]]},
            "recorded_global_machine_F_gate": global_flag,
            "relative_nonregression_gate": relative, "baseline_gate": absolute,
            "incumbent_baseline_feasible": incumbent_feasible,
            "three_pointwise_predicates_pass": global_flag and all(relative.values()) and all(absolute.values()),
            "quality_full_policy_domain_valid": all(incumbent_feasible.values()),
            "old_loss_means": {k: rat(v) for k, v in old_m.items()},
            "candidate_loss_means": {k: rat(v) for k, v in new_m.items()},
            "loss_change": {k: rat(new_m[k] - old_m[k]) for k in old_m},
            "no_counterfactual_new_trajectory_claim": True,
        }
        rows.append(row)
        grouped.setdefault(label, []).append(row)
    for label, group in grouped.items():
        trials = [r["trial"] for r in group]
        if trials != list(range(len(trials))) or not 1 <= len(trials) <= 6:
            raise ValueError("original evaluated-prefix menu")
        accepted = [r for r in group if r["recorded_global_machine_F_gate"]]
        if len(accepted) != 1 or accepted[0]["trial"] != len(group) - 1:
            raise ValueError("original first-F-accept exit")
        kept = [r["trial"] for r in group if r["three_pointwise_predicates_pass"]]
        by_step[label] = {
            "observed_trials": len(group), "never_executed_later_trials": list(range(len(group), 6)),
            "original_selected": accepted[0]["trial"], "observed_three_gate_candidates": kept,
            "cannot_infer_no_eligible_later_candidate": not bool(kept) and len(group) < 6,
            "incumbent_domain_valid": accepted[0]["quality_full_policy_domain_valid"],
        }
    counts = {"observed_trials": len(rows), "old_selected_updates": 24,
              "observed_relative_pass": sum(all(r["relative_nonregression_gate"].values()) for r in rows),
              "observed_baseline_pass": sum(all(r["baseline_gate"].values()) for r in rows),
              "observed_three_predicates_pass": sum(r["three_pointwise_predicates_pass"] for r in rows),
              "old_selected_relative_pass": sum(r["recorded_global_machine_F_gate"] and all(r["relative_nonregression_gate"].values()) for r in rows),
              "old_selected_baseline_pass": sum(r["recorded_global_machine_F_gate"] and all(r["baseline_gate"].values()) for r in rows),
              "unexecuted_old_proposal_suffixes": sum(6 - len(v) for v in grouped.values())}
    return {
        "schema": "hepta.saved-old-trial-quality-shadow.v1", "passed": True,
        "counts": counts, "per_step": by_step, "all_observed_trials": rows,
        "baseline_mean_MSE": {k: rat(v) for k, v in thresholds.items()},
        "scope": "classification at the 24 original basepoints, not new initialization or a new training trajectory",
        "global_gate_scope": "original recorded machine-F decision; no new exact-risk evaluation",
        "new_work": {"model": 0, "training": 0, "native": 0, "sqrt": 0, "implicit_roots": 0, "provider": 0},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input-dir", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    paths = {name: args.input_dir / name for name in PINS}
    paths["SHADOW_OLD_TRIALS.py"] = Path(__file__).resolve()
    paths["SHADOW_FREEZE.json"] = Path(__file__).resolve().with_name("SHADOW_FREEZE.json")
    before, after, raw = {}, {}, {}
    result = {"passed": False, "primary_error": None, "integrity_errors": [], "final_write_error": None}
    try:
        for name, path in paths.items():
            raw[name] = path.read_bytes()
            before[name] = identity(raw[name])
        freeze = parse(raw["SHADOW_FREEZE.json"])
        if freeze["source"] != before["SHADOW_OLD_TRIALS.py"]:
            raise ValueError("shadow source freeze")
        for name, expected in PINS.items():
            if before[name] != {"bytes": expected[0], "sha256": expected[1]}:
                raise ValueError("pinned original input mismatch " + name)
        result["audit"] = qualify(raw)
    except BaseException:
        result["primary_error"] = traceback.format_exc()
    finally:
        for name, expected in before.items():
            try:
                after[name] = identity(paths[name].read_bytes())
                if after[name] != expected:
                    raise ValueError("before/after changed " + name)
            except BaseException:
                result["integrity_errors"].append({"name": name, "error": traceback.format_exc()})
        result.update(before=before, after=after)
        result["passed"] = result["primary_error"] is None and not result["integrity_errors"]
    try:
        data = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        if len(data) > 2 * 1024 * 1024:
            raise ValueError("shadow result cap")
        with args.output.open("xb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        if args.output.read_bytes() != data:
            raise OSError("shadow full readback")
    except BaseException:
        result["passed"] = False
        result["final_write_error"] = traceback.format_exc()
    print(json.dumps({"passed": result["passed"], "primary_error": result["primary_error"],
        "integrity_errors": result["integrity_errors"], "final_write_error": result["final_write_error"],
        "counts": result.get("audit", {}).get("counts")}, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
