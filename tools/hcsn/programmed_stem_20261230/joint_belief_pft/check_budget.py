"""Validate original and strict envelopes using exact budgeted dual bounds."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import Audit, F, q, check, upper_sqrt, away, decode, dot
from frozen import ROOT, SOURCE, sha, tasks, get, json


def budget_lower(a, k, lam, nu, cap, multiplier):
    check(nu >= 0 and min(lam.values()) >= 0)
    g = [sum(l*a.y[i]*a.h[i][j] for i, l in lam.items())/a.r[j] for j in range(k, 60)]
    soft = [max(F(0), abs(x)-nu) for x in g]
    linear = sum(l*(multiplier*a.m[i]-a.y[i]*a.z[i]) for i, l in lam.items()) - cap*nu
    return max(F(0), linear)**2 / (4*dot(soft, soft))


def check_case(a, records, original):
    ref = original["reference_l1"]
    _, _, (baseline, prior_energy), _ = a.verify("reference_l1", ref)
    fixed = original["lock24_l1_1.1"]
    _, _, _, _ = a.verify("lock24_l1_1.1", fixed)
    strict24, _ = a.dual(24, decode(fixed["dual"], 354), q(1.1))
    check(strict24 > baseline)
    out = dict(cap=away(baseline, 1), exact_cap=str(baseline), strict24_l1_lower=away(strict24, -1),
               strict24_budget_deficit_lower=away(strict24 - baseline, -1), variants={})
    expected = {"lock0_same", "lock0_trim", "lock0_strict", "lock24_same", "lock24_trim"}
    check(set(records) == expected)
    for tag, v in records.items():
        r, _, (cost, energy), _ = a.verify(tag, v)
        k = v["lock"]
        factor = q(1.1) if tag.endswith("strict") else F(1)
        cap = baseline - (q(.001) if tag.endswith("trim") else 0)
        check(q(v["multiplier"]) == factor)
        lam = decode(v["dual"], 354)
        nu = q(float.fromhex(v["nu"]))
        lo = budget_lower(a, k, lam, nu, cap, factor)
        feasible = (r["failed_requested_including_guard"] == 0 and cost <= cap)
        r.update(envelope_energy_lower=away(lo, -1), actual_cap=away(cap, 1),
                 within_cap=cost <= cap, within_envelope=feasible,
                 l1_saving_lower=away(baseline-cost, -1),
                 energy_saving_fraction_lower=away((prior_energy-energy)/prior_energy, -1),
                 best_possible_saving_fraction_upper=away((prior_energy-lo)/prior_energy, 1))
        if feasible:
            check(energy >= lo)
            r["distance_to_capped_optimum_upper"] = upper_sqrt(4*(energy-lo))
        if factor == 1:
            check(feasible)
        out["variants"][tag] = r
    return out


def main():
    raw = (ROOT / "CAPPED.json").read_bytes()
    fields = json.loads(raw)
    original = (ROOT / "EDITS.json").read_bytes()
    check(fields["upstream"] == SOURCE)
    result = dict(capped_sha=sha(raw), original_sha=sha(original), cases={})
    for name, p in tasks():
        case = check_case(Audit(p), fields["cases"][name],
                          json.loads(original)["cases"][name]["variants"])
        result["cases"][name] = case
        print(name, case["cap"], case["strict24_l1_lower"], flush=True)
        for key, rec in case["variants"].items():
            print(key, rec["within_envelope"], rec["cost_l1"], rec["energy"],
                  rec["envelope_energy_lower"], rec["energy_saving_fraction_lower"],
                  rec["best_possible_saving_fraction_upper"], rec["max_old_score_change"],
                  rec["columns_changed"], rec["excess_min"], rec["max_dot_bound"], flush=True)
    dest = ROOT / "BUDGET.json"
    payload = (json.dumps(result, sort_keys=True, indent=1, allow_nan=False) + "\n").encode()
    if sys.argv[1:] == ["--write"]:
        with dest.open("xb") as f:
            f.write(payload)
    else:
        check(not sys.argv[1:] and payload == dest.read_bytes(), "budget verifier replay mismatch")
    print(dest.name, len(payload), sha(payload), flush=True)


if __name__ == "__main__":
    main()
