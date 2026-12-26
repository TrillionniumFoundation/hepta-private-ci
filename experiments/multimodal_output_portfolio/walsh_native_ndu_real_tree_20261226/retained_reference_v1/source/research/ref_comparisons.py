"""Complete retained-word comparisons and common-scale diagnostics."""
from fractions import Fraction
import math
import numpy as np
from ref_contract import (PATHS,INTERNAL,REF,NATIVE_FLOATS,compare,words,
    exact_difference,same,array)
from ref_math import ce,context,moment_ce

def moment_diagnostic(table,meter):
    log_mass=np.stack([table["nodes"][p]["log_reach"]+
                       table["nodes"][p]["log_policy"][:,0] for p in PATHS],axis=1)
    matrix=np.stack([table["nodes"][p]["moment"] for p in PATHS],axis=1)
    returned=meter.call("moment_ce",moment_ce,log_mass,matrix)
    net=array(returned["pre_extra_context"]-table["extra_initial"],(2,))
    root,tilt=meter.call("context_ce",context,net)
    value={"log_mass":array(log_mass,(2,21)),"moment_matrix":array(matrix,(2,21)),
        "pre_extra_context":returned["pre_extra_context"],"context_values":net,
        "context_posterior":tilt,"root":root,"path_posterior":returned["path_tilt"],
        "global_posterior":array(tilt[:,None]*returned["path_tilt"],(2,21)),
        "physical_mass":returned["saved_log_weight_mass"],
        "scope":"Same unmodified saved independent moments and original log weights; no new hard quality"}
    meter.snapshot("moment_complete_return",value)
    return value

def original_comparison(table,replayed,moment):
    checks=[]
    for p in PATHS:
        node=table["nodes"][p]
        for label,actual,expected in (
            ("values",replayed["values"][p],node["saved_value"]),
            ("actions",replayed["action_values"][p],node["saved_actions"]),
            ("posterior",replayed["action_posteriors"][p],node["saved_posterior"])):
            checks.append(compare(label+repr(p),actual,expected))
        for a in ((1,2) if p in INTERNAL else ()):
            for i,old in enumerate(node["steps"][a]):
                new=replayed["steps"][p,a][i]
                checks.append(compare("native"+repr((p,a,i)),
                    tuple(new["native"][k] for k in NATIVE_FLOATS),
                    tuple(old["saved_native"][k] for k in NATIVE_FLOATS)))
                checks.append(compare("cubic"+repr((p,a,i)),
                    (new["value"],new["net_value"],new["residual"],new["denominator"]),
                    (old["saved_value"],old["saved_net"],old["saved_residual"],old["saved_denominator"])))
    for label,actual,expected in (
        ("context",replayed["context_values"],table["saved_context_values"]),
        ("context_tilt",replayed["context_posterior"],table["saved_context_posterior"]),
        ("root",replayed["recursive_ndu"],table["saved_recursive_ndu"]),
        ("external_root",moment["root"],table["saved_external_ce"]),
        ("external_path_tilt",moment["global_posterior"],table["saved_external_path_posterior"]),
        ("physical_path_mass",moment["physical_mass"],table["saved_physical_path_mass"])):
        checks.append(compare(label,actual,expected))
    return {"identities":table["identities"],"checks":tuple(checks),
        "number_of_comparisons":len(checks),
        "maximum_absolute_error":max(c["max_absolute_error"] for c in checks),
        "all_word_equal":all(c["all_word_equal"] for c in checks),
        "within_prefrozen_numeric_tolerance":all(c["passed"] for c in checks),
        "word_equality_and_numeric_gate_are_separate":True,
        "native_digest_equality_required":False,"native_numeric_words_compared":True,
        "outward_graph_enclosure_claimed":False}

def paired(table,original,reference,gates,base_table):
    node_rows=[]
    for p in PATHS:
        node=table["nodes"][p];base=base_table["nodes"][p]
        scalar_rows=[]
        for a in ((1,2) if p in INTERNAL else ()):
            for i,old in enumerate(node["steps"][a]):
                index=(p,a,i)
                old_value=original["steps"][p,a][i];ref_value=reference["steps"][p,a][i]
                scalar_rows.append({"action":a,"row":i,"original_coefficients":old["coefficients"],
                    "reference_coefficients":REF,
                    "coefficient_difference":tuple(REF[k]-old["coefficients"][k] for k in range(3)),
                    "original_stored_features":old["features"],"current_fee":old["current_fee"],
                    "raw_weights":old["raw_weights"],"increments":old["increments"],
                    "original_mean":old_value["mean"],"reference_mean":ref_value["mean"],
                    "original_z":old_value["z"],"reference_z":ref_value["z"],
                    "original_cubic_value":old_value["value"],"reference_cubic_value":ref_value["value"],
                    "original_net_value":old_value["net_value"],"reference_net_value":ref_value["net_value"],
                    "whole_box_guard":gates[index]})
        node_rows.append({"path":p,"node_identity":node["node_identity"],
            "policy_words":words(node["policy"]),"log_policy_words":words(node["log_policy"]),
            "log_reach_words":words(node["log_reach"]),
            "policy_words_equal_to_baseline":same(node["policy"],base["policy"]),
            "policy_word_difference_count_vs_baseline":int(np.count_nonzero(
                node["policy"].view(np.uint64)!=base["policy"].view(np.uint64))),
            "gross_words":words(node["gross"]),"gross_difference_vs_baseline":tuple(
                float(x) for x in node["gross"]-base["gross"]),
            "fixed_moments_word_equal_to_baseline":same(node["moment"],base["moment"]),
            "original_action_values":words(original["action_values"][p]),
            "reference_action_values":words(reference["action_values"][p]),
            "original_posterior":words(original["action_posteriors"][p]),
            "reference_posterior":words(reference["action_posteriors"][p]),
            "scalar_rows":tuple(scalar_rows)})
    return {"identities":table["identities"],
        "source_saved_recursive_ndu":table["saved_recursive_ndu"],
        "original_recursive_ndu":original["recursive_ndu"],
        "reference_recursive_ndu":reference["recursive_ndu"],
        "original_minus_reference_saved_word_difference":exact_difference(
            original["recursive_ndu"],reference["recursive_ndu"]),
        "original_context_values":tuple(map(float,original["context_values"])),
        "reference_context_values":tuple(map(float,reference["context_values"])),
        "original_context_posterior":tuple(map(float,original["context_posterior"])),
        "reference_context_posterior":tuple(map(float,reference["context_posterior"])),
        "original_fee_sensitivity_at_root":tuple(-float(x) for x in original["context_posterior"]),
        "reference_fee_sensitivity_at_root":tuple(-float(x) for x in reference["context_posterior"]),
        "row_fixed_fees":tuple(map(float,table["row_fixed_fees"])),
        "base_setup_copy":table["base_setup_copy"],
        "extra_initial":tuple(map(float,table["extra_initial"])),
        "whole_box_monotone_original":all(v["profiles"]["original"][
            "strict_monotonicity_proved_on_entire_box"] for v in gates.values()),
        "whole_box_monotone_reference":all(v["profiles"]["reference"][
            "strict_monotonicity_proved_on_entire_box"] for v in gates.values()),
        "node_rows":tuple(node_rows),
        "scope":"Same retained strategy and physical law within each pair; coefficients alone replaced for this diagnostic",
        "no_actor_only_causal_decomposition":True,"no_new_hard_quality":True}

def cross_endpoint_summary(pairs):
    base=pairs[0];out=[]
    for index,row in enumerate(pairs):
        actual=Fraction(row["original_recursive_ndu"])-Fraction(base["original_recursive_ndu"])
        reference=Fraction(row["reference_recursive_ndu"])-Fraction(base["reference_recursive_ndu"])
        difference=actual-reference
        saved=Fraction(row["source_saved_recursive_ndu"])-Fraction(base["source_saved_recursive_ndu"])
        def q(v):return {"numerator":str(v.numerator),"denominator":str(v.denominator)}
        out.append({"index":index,"owner":row["identities"]["owner"],
            "source_saved_original_gain_words":q(saved),
            "replayed_original_gain_return_words":q(actual),"reference_gain_return_words":q(reference),
            "difference_of_gains_return_words":q(difference),
            "not_an_additive_causal_effect_or_fixed_quality_improvement":True})
    return tuple(out)
