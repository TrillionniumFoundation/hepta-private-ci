"""Read-only Fraction checks of a retained finite-policy RESULT; no candidate import."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import math

BASE = Path("/workspace/scratch/288d085a0982/ndu-policy-frontier-draft")
OUT = Path("/tmp/ndu-policy-frontier-independent-288d085a")
EXPECTED_SHA = "c5ee61d9a7fe31c13e5a9c432c194cd57daa26110dc7ad4209e63e98f9ce85ee"
checks = []

def check(name, condition):
    checks.append({"name": name, "passed": bool(condition)})
    if not condition:
        raise AssertionError(name)

def frac(value):
    if isinstance(value, dict):
        return F(int(value["numerator"]), int(value["denominator"]))
    return F(value)

def word(value):
    return F.from_float(float(value))

def box(record):
    return frac(record["lower"]), frac(record["upper"])

def contains(record, value):
    lo, hi = box(record)
    return lo <= value <= hi

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

raw = (BASE/"actual_16da8b16"/"RESULT.json").read_bytes()
result = json.loads(raw)
freeze_raw = (BASE/"SOURCE_FREEZE.json").read_bytes()
freeze = json.loads(freeze_raw)
execution_raw = (BASE/"actual_16da8b16"/"EXECUTION_RECEIPT.json").read_bytes()
execution = json.loads(execution_raw)
check("retained_result_identity", len(raw) == 458897 and identity(raw)["sha256"] == EXPECTED_SHA)
check("retained_freeze_identity", identity(freeze_raw)["sha256"] == result["source_freeze_sha256"])
check("science_before_after_equal_to_freeze",
      result["source_before"] == result["source_after"] == freeze["files"])
check("current_fourteen_sources_still_match",
      all(identity((BASE/name).read_bytes()) == pin for name, pin in freeze["files"].items()))
check("external_success_and_reap", execution["returncode"] == 0
      and execution["failure"] is None and execution["reaped_child"])
check("external_result_identity", execution["artifacts_before_receipt"]["RESULT.json"] == identity(raw))
check("external_before_after_equal", execution["source_before"] == execution["source_after"]
      and execution["source_before"]["SOURCE_FREEZE.json"] == identity(freeze_raw))
check("all_predeclared_work_matches", all(result["work"][section][key] == value
      for section, items in result["predeclared_work"].items() for key, value in items.items()))
check("zero_unfinished_and_unexpected_failure", result["fatal"] is None
      and result["work"]["unfinished_point_root_attempts"] == 0 and result["recheck_error"] is None)
check("no_model_native_owner_hia_or_reference_inverse", all(result[key] == 0 for key in (
      "model_calls", "native_calls", "owner_calls", "hia_calls", "historical_reference_inverse_solves")))

summaries = []
shadow_count = 0
for row in result["cases"]:
    name = row["name"]
    progress = row["progress"]
    problem, planning, evaluation = (progress[k] for k in ("problem", "planning", "evaluation"))
    check(name+"/complete", row["passed"] and row["frontier_complete"]
          and planning["completed"] and evaluation["complete"])
    planned = {p["id"]: p for ps in planning["node_plans"].values() for p in ps}
    known, exact = {}, {}
    for leaf in evaluation["leaves"]:
        cid, node = leaf["plan"]["id"], problem["nodes"][leaf["plan"]["node"]]
        check(name+"/"+cid+"/original_exact_leaf",
              leaf["exact_value"] == node["value"] and leaf["exact_tangent"] == node["tangent"]
              and contains(leaf["value_interval"], frac(node["value"]))
              and contains(leaf["jvp_interval"], frac(node["tangent"])))
        known[cid] = leaf
        exact[cid] = (frac(node["value"]), frac(node["tangent"]))
    for candidate in evaluation["candidates"]:
        plan = candidate["plan"]; cid = plan["id"]
        node = problem["nodes"][plan["node"]]
        action = next(a for a in node["actions"] if a["label"] == plan["action"])
        check(name+"/"+cid+"/exact_symbolic_plan", plan == planned[cid])
        check(name+"/"+cid+"/all_children_connected",
              [c["id"] for c in candidate["children"]] == [c["candidate"] for c in plan["children"]]
              and all(c["value"] == known[c["id"]]["value_interval"]
                      and c["tangent"] == known[c["id"]]["jvp_interval"]
                      for c in candidate["children"]))
        bindings = {node["decision_key"]: action["label"]}
        compatible = True
        for child in plan["children"]:
            for key, label in planned[child["candidate"]]["witness"].items():
                compatible &= key not in bindings or bindings[key] == label
                bindings[key] = label
        check(name+"/"+cid+"/compatible_witness", compatible and bindings == plan["witness"])
        child_names = [c["node"] for c in plan["children"]]
        ids = [candidate["source_index"], *candidate["destination_indices"]]
        check(name+"/"+cid+"/observation_indices", [child_names[i] for i in ids] ==
              [action["source_child"], *[m["child"] for m in action["marks"]]])
        p = {k: word(v) for k, v in action["profile"].items()}
        d = {k: word(v) for k, v in action["direction"].items()}
        event = [p["h"]*word(m["rate"]) for m in action["marks"]]
        devent = [d["h"]*word(m["rate"])+p["h"]*word(m["rate_jvp"]) for m in action["marks"]]
        probabilities = [1-sum(event), *event]
        dp = [-sum(devent), *devent]
        fees = [F(0), *[word(m["fee"]) for m in action["marks"]]]
        dfees = [F(0), *[word(m["fee_jvp"]) for m in action["marks"]]]
        certificate = candidate["interval_certificate"]; law = certificate["law"]
        check(name+"/"+cid+"/original_euler_and_fee_words",
              list(map(frac, law["probabilities"])) == probabilities
              and list(map(frac, law["probability_jvp"])) == dp
              and list(map(frac, law["fees"])) == fees
              and list(map(frac, law["fee_direction"])) == dfees
              and law["destination_ids"] == ids)
        for k, child_index in enumerate(ids):
            child = candidate["children"][child_index]
            u, z = box(child["value"]), box(child["tangent"])
            check(name+"/"+cid+"/net_atom_"+str(k),
                  contains(law["net_atoms"][k], u[0]-fees[k])
                  and contains(law["net_atoms"][k], u[1]-fees[k])
                  and contains(law["net_tangents"][k], z[0]-dfees[k])
                  and contains(law["net_tangents"][k], z[1]-dfees[k]))
        check(name+"/"+cid+"/complete_parent_and_error_gates",
              candidate["accepted"] and certificate["accepted"]
              and candidate["point_proposal_only"] and candidate["full_child_intervals_used_for_parent"]
              and candidate["value_interval"] == certificate["root_interval"]
              and candidate["jvp_interval"] == certificate["jvp_interval"]
              and frac(certificate["value_error_upper"]) <= frac(certificate["value_tolerance_lower"])
              and frac(certificate["jvp_error_upper"]) <= frac(certificate["jvp_tolerance_lower"]))
        shadow = candidate["exact_shadow"]
        if shadow["value_proved"]:
            shadow_count += 1
            check(name+"/"+cid+"/shadow_domain", p["lam"] == p["beta"] == 0
                  and not shadow["from_returned_F64_point"])
            ys, zs = [], []
            for k, child_index in enumerate(ids):
                child_id = candidate["children"][child_index]["id"]
                y, z = exact[child_id][0]-fees[k], exact[child_id][1]-dfees[k]
                ys.append(y); zs.append(z)
                atom = shadow["atoms"][k]
                check(name+"/"+cid+"/shadow_atom_"+str(k),
                      atom["candidate"] == child_id and frac(atom["value"]) == y
                      and frac(atom["tangent"]) == z
                      and frac(atom["probability"]) == probabilities[k]
                      and frac(atom["probability_jvp"]) == dp[k])
            mu = sum(q*y for q, y in zip(probabilities, ys))
            dmu = sum(dq*y+q*z for dq, q, y, z in zip(dp, probabilities, ys, zs))
            value, tangent = frac(shadow["value"]), frac(shadow["tangent"])
            m, dm = 1+p["h"]*p["rho"], d["h"]*p["rho"]+p["h"]*d["rho"]
            hc, dhc = p["h"]*p["c"], d["h"]*p["c"]+p["h"]*d["c"]
            check(name+"/"+cid+"/shadow_multiplication_identities",
                  m*value == mu-hc and m*tangent == dmu-dhc-value*dm
                  and frac(shadow["mean"]) == mu and frac(shadow["mean_jvp"]) == dmu
                  and contains(candidate["value_interval"], value)
                  and contains(candidate["jvp_interval"], tangent))
            exact[cid] = value, tangent
        else:
            check(name+"/"+cid+"/nonlinear_shadow_not_claimed",
                  p["lam"] != 0 or p["beta"] != 0 or any(
                      c["id"] not in exact for c in candidate["children"]))
        known[cid] = candidate
    root_ids = [p["id"] for p in planning["node_plans"][problem["root"]]]
    roots = [known[cid] for cid in root_ids]
    selection = row["selection"]
    best_lower = max(box(c["value_interval"])[0] for c in roots)
    possible = [c for c in roots if box(c["value_interval"])[1] >= best_lower]
    check(name+"/possible_active", selection["possible_active"] == [c["plan"]["id"] for c in possible])
    if selection["status"] == "UNIQUE_GLOBAL_BRANCH":
        winner = known[selection["selected_candidate"]]
        check(name+"/strict_root_selection",
              all(c is winner or box(winner["value_interval"])[0] > box(c["value_interval"])[1] for c in roots)
              and selection["jvp_interval"] == winner["jvp_interval"]
              and not selection["exact_point_tie_proved"])
    else:
        value = frac(selection["exact_value"])
        check(name+"/proved_tie_and_derivative_max",
              selection["status"] == "EXACT_POINT_TIE_DIRECTIONAL_MAX"
              and all(exact[c["plan"]["id"]][0] == value for c in possible)
              and box(selection["jvp_interval"]) == (
                  max(box(c["jvp_interval"])[0] for c in possible),
                  max(box(c["jvp_interval"])[1] for c in possible)))
    if name == "nonmonotone_child_choice":
        values = row["checks"]
        for field, n in (("sqrt481", 481), ("sqrt5", 5)):
            a, b = frac(values[field]["lower"]), frac(values[field]["upper"])
            check(name+"/"+field+"/retained_square_witness", a*a < n < b*b)
        a, b = (frac(values["sqrt481"][k]) for k in ("lower", "upper"))
        c, e = (frac(values["sqrt5"][k]) for k in ("lower", "upper"))
        intervals = {"independent_selected_value": ((49-3*b)/40, (49-3*a)/40),
                     "independent_rejected_value": ((5-3*e)/4, (5-3*c)/4),
                     "independent_selected_jvp": ((1-27/a)/8, (1-27/b)/8)}
        check(name+"/retained_closed_form_bounds", all(
            (frac(values[k]["lower"]), frac(values[k]["upper"])) == v for k, v in intervals.items()))
        check(name+"/positive_exact_gap", intervals["independent_selected_value"][0] >
              intervals["independent_rejected_value"][1])
        wide = values["coarsened_root_view"]["selection"]
        check(name+"/wide_comparison_hull_no_extra_solve",
              wide["status"] == "UNSEPARATED_ACTIVE_HULL" and wide["selected_candidate"] is None
              and box(wide["jvp_interval"]) == (
                  min(box(c["jvp_interval"])[0] for c in roots), max(box(c["jvp_interval"])[1] for c in roots))
              and values["coarsened_root_view"]["additional_roots"] ==
                  values["coarsened_root_view"]["additional_enclosures"] == 0)
    if name == "sub_ulp_true_gap":
        a = next(c for c in roots if c["plan"]["witness"]["root"] == "A")
        b = next(c for c in roots if c["plan"]["witness"]["root"] == "B")
        check(name+"/same_point_different_exact_values",
              a["point_result"]["value"] == b["point_result"]["value"] == -.5
              and exact[a["plan"]["id"]][0]-exact[b["plan"]["id"]][0] == F(1,2**56)
              and selection["selected_candidate"] == a["plan"]["id"])
    if name == "repeated_marks_one_child":
        check(name+"/same_child_random_fee_moments", all(
            c["distinct_child_count"] == 1 and c["destination_indices"] == [0,0]
            and all(p["same_child"] for p in c["interval_certificate"]["law"]["pair_records"])
            and contains(c["interval_certificate"]["law"]["variance"], F(1,32))
            and contains(c["interval_certificate"]["law"]["variance_jvp"], F(1,512)) for c in roots))
    if name == "shared_decision_key":
        check(name+"/two_conflicts_rejected_without_numeric_work",
              len(planning["conflicts"]) == 2 and all(
                  c["proposal_calls"] == c["enclosure_calls"] == 0 for c in planning["conflicts"])
              and {c["plan"]["witness"]["shared"] for c in roots} == {"A","B"})
    summaries.append({"name":name,"status":selection["status"],
                      "selected_witness":selection["selected_witness"],
                      "value_interval":selection["value_interval"],
                      "jvp_interval":selection["jvp_interval"]})
check("fourteen_original_rational_shadow_chains", shadow_count == 14)
report = {"schema":"hepta.finite-policy-frontier.independent-readback.v1",
          "passed":all(c["passed"] for c in checks),"checks":checks,
          "retained_result":identity(raw),"retained_execution_receipt":identity(execution_raw),
          "source_freeze_sha256":identity(freeze_raw)["sha256"],"cases":summaries,
          "retained_work":result["work"],"retained_inner_seconds":result["elapsed_seconds"],
          "retained_outer_seconds":execution["elapsed_seconds"],
          "scope":"read-only original certificates, Fraction identities, containment, hashes; no candidate import",
          "new_point_roots":0,"new_interval_enclosures":0,"new_sqrt_calls":0,
          "new_model_calls":0,"policy_optimum_scope":"fixed-root precommitment on the declared finite deterministic policy class"}
OUT.mkdir(mode=0o700,parents=True,exist_ok=False)
body=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
with (OUT/"INDEPENDENT_ACTUAL_READBACK.json").open("xb") as stream:
    stream.write(body)
print(json.dumps({"passed":report["passed"],"checks":len(checks),"output":str(OUT),
                  "identity":identity(body),"new_point_roots":0,"new_interval_enclosures":0}))
