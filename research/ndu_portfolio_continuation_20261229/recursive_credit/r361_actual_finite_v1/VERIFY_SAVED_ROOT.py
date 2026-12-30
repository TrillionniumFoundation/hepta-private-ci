"""Root saved-result validation. Never imports or runs the candidate or a solver."""
import hashlib
import json
from collections import Counter
from fractions import Fraction as F
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHECKS = Counter()

def check(condition, label):
    CHECKS[label] += 1
    if not condition:
        raise AssertionError(label)

def q(x):
    return F(x)

def interval(v):
    if isinstance(v, dict):
        return q(v["lo"]), q(v["hi"])
    return q(v), q(v)

def product(a, b):
    a, b = interval(a), interval(b)
    values = [x * y for x in a for y in b]
    return min(values), max(values)

def max_error(a, b):
    a, b = interval(a), interval(b)
    return max(abs(a[0] - b[1]), abs(a[1] - b[0]))

def scan_intervals(value):
    if isinstance(value, dict):
        if set(value) == {"lo", "hi"}:
            lo, hi = interval(value)
            check(lo <= hi, "ordered_saved_interval")
        else:
            for child in value.values():
                scan_intervals(child)
    elif isinstance(value, list):
        for child in value:
            scan_intervals(child)

expected = {
    "ROWS.jsonl": (2373636, "6698917a67d95f4f30490079c40c1dceb1005766af6826d02fc73efcd0fffb18"),
    "RESULT.json": (2206, "f864d351105a235cc4b624cc7b23172c909024e5f708f7fa1f9ddf4d95a6ad3d"),
    "WORK.json": (977, "2eb0b23807004e485b82f88c5be66aeeada88c58f13c0318cf58338a16758d37"),
    "FAILURE.json": (55, "b92719c765383e6d4055f4a25f8a87da776045a026713f47c678a18526ed5447"),
    "FINAL_RECEIPT.json": (972, "02ce82311cca401f2b0b28fbe81b78d012c82bb098997affda6a7bdcaaee61bb"),
    "STARTED.json": (919, "765f196974deea397859abdb1ca6f5d58016beac0e592d6a5eb4f8fa16be3ac4"),
    "stdout.log": (896, "f380da7121aaa5106c18e4cf39b54ca715fde5a2569a55b2bc822d038e0728af"),
    "stderr.log": (0, "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"),
}
for name, (size, sha) in expected.items():
    raw = (ROOT / name).read_bytes()
    check((len(raw), hashlib.sha256(raw).hexdigest()) == (size, sha), "normal_manifest_full_file")
rows = [json.loads(line) for line in (ROOT / "ROWS.jsonl").read_text().splitlines()]
counts = Counter(r["kind"] for r in rows)
check(counts == {"Q1": 516, "Q2": 18, "REJECTION": 12, "BOUNDARY": 2}, "full_menu_inventory")
for row in rows:
    scan_intervals(row)
report = json.loads((ROOT / "RESULT.json").read_bytes())
work = json.loads((ROOT / "WORK.json").read_bytes())["observed"]
check(json.loads((ROOT / "FAILURE.json").read_bytes())["first_error"] is None, "original_no_error")
check(report["status"] == "FINITE_MENU_PASS", "original_status")
profiles = {"Q1-A": (F(0), F(0)), "Q1-B": (F(1,16), F(0)),
            "Q1-C": (F(1,4), F(0)), "Q1-D": (F(1,16), F(1,4))}
adopted = Counter()
unavailable = 0
all_decisions = 0
for name, (beta, lam) in profiles.items():
    selected = [r for r in rows if r["kind"] == "Q1" and r["profile"] == name]
    check([r["k"] for r in selected] == list(range(129)), "complete_binomial_types")
    check(sum(q(r["exact_weight"]) for r in selected) == 1, "exact_probability_total")
    for row in selected:
        k = row["k"]
        check((q(row["beta"]), q(row["lambda"]), row["n"]) == (beta, lam, 128), "fixed_profile")
        check(q(row["exact_weight"]) == F(comb(128,k), 2**128), "exact_type_weight")
        check(row["moment_event"] == (40 <= k <= 88), "event_membership")
        empirical = row["empirical"]
        check([q(empirical[x]) for x in ("mu","m2","a1","a2")] ==
              [-F(k,128), F(k,128), -F(k,64), F(k,64)], "saved_empirical_moments")
        check(q(empirical["variance"]) == F(k,128) * (1-F(k,128)), "saved_variance")
        for stats in (empirical, row["true_at_center"]):
            lo, hi = interval(stats["r"])
            check(lo >= 0 and lo*lo <= 1+q(stats["variance"]) <= hi*hi, "sqrt_enclosure_without_sqrt")
            vlo, vhi = interval(stats["V"]); alo, ahi = interval(stats["advantage"])
            check((vlo,vhi) == (alo-1,ahi-1), "value_advantage_relation")
        if row["moment_event"]:
            for key, error in (("R", "e_R"), ("Gamma", "e_Gamma"), ("d", "e_dstat")):
                check(max_error(empirical[key], row["true_at_center"][key]) <= q(row[error]), "finite_moment_error")
            check(max_error(empirical["advantage"], row["true_at_center"]["advantage"]) <= q(row["e_R"])/2, "finite_value_error")
        check(len(row["decisions"]) == 4, "decision_inventory")
        for decision in row["decisions"]:
            all_decisions += 1
            available = decision["global_bound_available"]
            check(available == (row["moment_event"] and row["branch_gate"] == "strict_continue" and decision["E_theta_upper"] is not None), "bound_availability")
            if decision["E_theta_upper"] is None:
                check(decision["raw_S23_expression"] is None and not decision["adopt"], "undefined_derivative_withheld")
                unavailable += 1
                continue
            g, step, error, lj = map(q, [decision["Gbar"], decision["actual_displacement"], decision["E_theta_upper"], decision["LJ_entire_segment"]])
            lower = g*step-error*abs(step)-lj*step*step/2
            check(q(decision["raw_S23_expression"]) == lower, "exact_descent_lemma_expression")
            check(error == q(decision["raw_backward_residual_upper"])+q(row["xi"]), "gradient_error_assembly")
            check(decision["adopt"] == (available and lower > 0), "strict_positive_adoption")
            if available:
                check(q(decision["certified_S23_lower"]) == lower, "published_lower_identity")
                check(interval(decision["actual_gain"])[0] >= lower, "saved_oracle_gain_exceeds_lower")
                truth = product(row["true_at_center"]["d"], row["true_at_center"]["Gamma"])
                check(max(abs(g-truth[0]), abs(g-truth[1])) <= error, "saved_true_gradient_bound")
            else:
                unavailable += 1
                check(decision["certified_S23_lower"] is None, "unavailable_bound_withheld")
            if decision["adopt"]:
                adopted[name] += 1
                check(interval(decision["actual_gain"])[0] > 0, "no_false_adoption_in_saved_menu")
tail = sum(F(comb(128,k),2**128) for k in list(range(40))+list(range(89,129)))
check(q(report["Q1"]["exact_event_tail"]) == tail <= F(1,32), "exact_binomial_tail")
check(sum(adopted.values()) == report["Q1"]["adopted_decisions"] == 117, "aggregate_adoption")
check(unavailable == report["Q1"]["unavailable_decisions_retained"] == 1280, "unavailable_inventory")
for row in (r for r in rows if r["kind"] == "Q2"):
    alpha = q(row["alpha_each_stage"])
    eg1 = q(row["rG_C"])+q(row["xi_C"])+alpha*q(row["EG_terminal"])
    eg0 = q(row["rG_R"])+q(row["xi_R"])+alpha*eg1
    check(q(row["EG1"]) == eg1 and q(row["EG0"]) == eg0 == q(row["direct_unrolled_EG0"]), "global_gradient_recurrence")
    ev1 = q(row["rV_C"])+F(1,64)
    check(q(row["EV1"]) == ev1 and q(row["EV0"]) == q(row["rV_R"])+F(1,64)+alpha*ev1, "value_recurrence")
    check(abs(q(row["Gbar_C"])-q(row["true_G_C"])) <= eg1 and abs(q(row["Gbar_R"])-q(row["true_G_R"])) <= eg0, "actual_recursive_gradient_bound")
    check(row["M_complete"] == 3 and row["actions"] == {"gap":"1/16","strict":True,"winner":"a"}, "complete_graph_strict_action")
    check(row["e0_known_from_finite_oracle"] == row["e1_spatial"] == 0 and not row["fresh_iid_collection_claim"], "critic_scope_not_inflated")
rejects = {r["name"]:r for r in rows if r["kind"] == "REJECTION"}
for row in rejects.values():
    if "expected" in row:
        check(row["expected"] == row["observed"], "typed_rejection")
stale = rejects["stale_parameter_gradient_identity"]
check(q(stale["actual_gain"]) == -F(9,512) and q(stale["false_lower_if_E0_lie"]) == F(7,512), "stale_gradient_negative_preserved")
check(rejects["unknown_spatial_or_encoder_error"]["scope"] == {"S23":False,"global_gradient":False,"moments":True}, "unknown_encoder_error_withheld")
check(rejects["missing_segment_LJ_or_legality"]["scope"] == {"S23":False,"global_gradient":True,"moments":True}, "segment_error_withheld")
check(work["inverse_attempts"] == work["inverse_returns"] == 131 and work["inverse_iterations"] == 12576, "actual_nonlinear_work")
check(work["sqrt_attempts"] == work["sqrt_returns"] == 582 and work["rational_primitive_attempts"] == 14064747 < 16000000, "actual_arithmetic_work")
for field in ("model_forward_calls","model_backward_calls","optimizer_steps","fresh_samples","network_calls","child_processes","provider_calls_by_candidate","ordinary_ref_writes"):
    check(work[field] == 0, "zero_undeclared_work")
result = {"schema":"hepta.r361.root-saved-result-validation.v1","passed":True,"checks":dict(CHECKS),
          "check_total":sum(CHECKS.values()),"rows":len(rows),"decisions":all_decisions,
          "adopted_by_profile":dict(adopted),"unavailable_decisions":unavailable,
          "exact_tail":str(tail),"source_candidate_imports":0,"new_inverse_calls":0,
          "new_model_forward_backward_or_training":0,"scope":"Saved finite records, rational identities and reported enclosures; no fresh training or continuous-state proof."}
(ROOT/"ROOT_SAVED_VALIDATION.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
print(json.dumps(result,sort_keys=True))
