"""Compare floor results with independent segment analysis and full wires."""
from .q_anchors import check_anchor
from .q_decode import EnumValue, record
from .q_reference import reference
from .q_wires import check_wires

P = "affine_observation_floor_v1.contract."

def check_direct(case_id, supplied, returned, source, evidence, budget):
    spec = record(supplied, P + "FloorRequest", budget)
    result = record(returned, P + "FloorResult", budget)
    ref = reference(supplied, budget)
    check_anchor(case_id, ref, budget)
    budget.require(spec["outcome_ids"] == tuple("o%d" % i for i in range(ref["Y"])),
                   "fixed original branch identities")
    budget.require(result["outcome_ids"] == spec["outcome_ids"]
                   and result["binding"] == spec["binding"], "result input binding")
    branches = result["branches"]
    budget.require(type(branches) is tuple and len(branches) == ref["Y"], "all branch results")
    for index, branch in enumerate(branches):
        branch = record(branch, P + "BranchFloor", budget)
        budget.require(branch["outcome_id"] == spec["outcome_ids"][index], "original branch order")
        support = branch["support"]
        budget.require(type(support) is EnumValue and support.value == ref["kinds"][index],
                       "independent support classification")
        for key, ref_key in (("a", "a"), ("c", "c"), ("s", "s"),
                             ("basic_numerator", "basic"), ("improved_numerator", "improved")):
            budget.require(type(branch[key]) is int and branch[key] == ref[ref_key][index],
                           "all branch arithmetic: " + key)
    budget.require(result["denominator_exponent"] == ref["denominator_exponent"],
                   "common floor denominator")
    budget.require(result["global_basic_numerator"] == min(ref["basic"])
                   and result["global_improved_numerator"] == min(ref["improved"]),
                   "complete-law minimum across all branches")
    budget.require(result["all_branches_positive"] is (min(ref["improved"]) > 0),
                   "complete closed-segment positivity")
    budget.require(all(result[key] is None for key in
                       ("true_joint_law_floor", "physical_calibration", "full_host_cost")),
                   "unknown physical quantities remain null")
    budget.require(result["execution_authority"] == "DENY_ALL"
                   and result["scope"] == "DECLARED_AFFINE_JOINT_MODEL_ONLY", "floor scope")
    wires = check_wires(spec, result, ref, source, evidence, budget)
    return {"reference": ref, "work": result["work"], "wires": wires}
