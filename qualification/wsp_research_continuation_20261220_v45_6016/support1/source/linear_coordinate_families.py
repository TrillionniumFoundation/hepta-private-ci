"""Original-row support<=1 family analysis. Source only; no call on model data.
The caller must bind the completed baseline model and identical shared contract.
All arithmetic below is exact; no strict reserve or target is introduced.
"""
import struct
from fractions import Fraction as F
import load_shared_problem as common
import rational_f32 as rn
import f32_coordinate_interval as interval

def baseline_slacks(compiled, baseline_words, expected_failed, count, budget):
    need = common.need
    need(count.get("coordinate_baseline_slack_calls", 0) == 0, "one new complete baseline slack pass")
    common.add(count, "coordinate_baseline_slack_calls")
    need(len(baseline_words) == 147, "one fixed full Q147 baseline")
    b = [rn.f32_value(w) for w in baseline_words]
    common.add(count,"coordinate_baseline_F32_words_decoded",147)
    q0 = [common.frac(x) for x in compiled["q0"]]
    fixed_b = [common.frac(x) for x in compiled["theta0"][147:]]
    parent = compiled["parent_exact"]
    need(len(parent) == 196, "complete original parent")
    box_failed = [j for j in range(147) if abs(b[j]-parent[j]) > compiled["halfside"]]
    common.add(count, "coordinate_baseline_box_predicates", 147)
    norm2 = sum(((x-p)**2 for x,p in zip(b+fixed_b,parent)), F(0))
    common.add(count, "coordinate_baseline_full196_norm_summands", 196)
    objective = sum(((x-y)**2 for x,y in zip(b,q0)), F(0))
    common.add(count, "coordinate_baseline_Q147_objective_summands", 147)
    common.add(count,"coordinate_baseline_radius_checks")
    need(not box_failed and norm2 <= 16, "original fixed baseline box/R4, not guessed")
    hidden, forms = {}, {}
    def hvalue(origin,gid):
        key = (origin,gid)
        if key not in hidden:
            if origin == 0:
                raw,off = compiled["old_H_words"],392*gid
            else:
                raw,off = compiled["new_H_words"],compiled["new_gid_offsets"][gid]
            hidden[key] = [F.from_float(x) for x in struct.unpack_from("<49d",raw,off)]
            common.add(count, "coordinate_baseline_H_words_decoded",49)
        return hidden[key]
    def score(origin,gid,action):
        if action not in (1,2,3):return F(0)
        key = (origin,gid,action)
        if key not in forms:
            forms[key] = common.dot(hvalue(origin,gid),b[49*(action-1):49*action])
            common.add(count,"coordinate_baseline_Q_exact_forms")
            common.add(count,"coordinate_baseline_Q_exact_terms",49)
        return forms[key]
    need(len(compiled["identities"]) == len(compiled["original_active_rhs"]) == 13165,
         "complete original active row list")
    slacks,failed = [],{"old":[],"new":[]}
    for i,((origin,row,gid,w,u),rhs) in enumerate(zip(compiled["identities"],compiled["original_active_rhs"])):
        if i%64 == 0:budget("coordinate_complete_baseline_slacks",i)
        need(abs(rhs.numerator).bit_length() <= 264 and rhs.denominator.bit_length() <= 264,
             "same original33-byte rational RHS storage bound")
        common.add(count,"coordinate_baseline_rhs_storage_bound_checks")
        value = score(origin,gid,w)-score(origin,gid,u)-rhs
        slacks.append(value)
        if value<0:failed["old" if origin==0 else "new"].append(row)
        common.add(count,"coordinate_baseline_original_slacks")
    need(len(slacks) == 13165 and count.get("coordinate_baseline_Q_exact_forms",0)<=26330
         and count.get("coordinate_baseline_Q_exact_terms",0)<=1290170,"finite original form budget")
    common.add(count,"coordinate_baseline_slack_pass_completed")
    return {"b":b,"q0":q0,"norm2":norm2,"objective":objective,"hidden":hidden,
            "slacks":slacks,"failed":failed,"expected_failed_binding_matches":failed==expected_failed}

def complete_linear_families(compiled, base, count, budget):
    """Return exact rational delta intervals or exact emptiness for all147."""
    need = common.need
    need(count.get("complete_147_linear_family_passes",0)==0,"one complete family enumeration")
    common.add(count,"complete_147_linear_family_passes")
    b,parent,half = base["b"],compiled["parent_exact"],compiled["halfside"]
    families=[{"coordinate":j,"empty":False,
       "lower":parent[j]-half-b[j],"upper":parent[j]+half-b[j],
       "lower_source":{"kind":"original_outer_box","coordinate":j},
       "upper_source":{"kind":"original_outer_box","coordinate":j},
       "lower_tie_count":1,"upper_tie_count":1} for j in range(147)]
    for i,((origin,row,gid,w,u),slack) in enumerate(zip(compiled["identities"],base["slacks"])):
        if i%32 == 0:budget("complete147_original_linear_families",i)
        h=base["hidden"][(origin,gid)]
        coefficients=[]
        for action,sign in ((w,1),(u,-1)):
            if action not in (1,2,3):continue
            start=49*(action-1)
            for k,value in enumerate(h):
                if value:coefficients.append((start+k,value if sign==1 else -value))
        need(len({j for j,a in coefficients})==len(coefficients)<=98,"original disjoint Q blocks")
        support={j for j,a in coefficients}
        identity={"kind":"original_active_row","active_index":i,"identity":list(compiled["identities"][i])}
        common.add(count,"logical_dense_row_coordinate_slots_covered",147)
        common.add(count,"original_nonzero_row_coordinate_pairs",len(coefficients))
        common.add(count,"original_zero_row_coordinate_pairs",147-len(coefficients))
        if slack<0:
            for j in range(147):
                if j not in support and not families[j]["empty"]:
                    families[j].update(empty=True,empty_reason="negative_row_zero_coordinate_coefficient",
                        empty_witness=dict(identity,baseline_slack_exact=str(slack)))
                    common.add(count,"families_refused_by_zero_coefficient")
        for j,a in coefficients:
            f=families[j]
            if f["empty"]:
                common.add(count,"already_empty_family_nonzero_rows_skipped")
                continue
            # delta >= -slack/a for a>0, <= for a<0.
            # Compare integer products before normalizing a new Fraction.
            numerator=-slack.numerator*a.denominator
            denominator=slack.denominator*a.numerator
            if denominator<0:numerator,denominator=-numerator,-denominator
            need(denominator>0,"nonzero coefficient gives positive normalized denominator")
            side="lower" if a>0 else "upper"
            current=f[side]
            difference=numerator*current.denominator-current.numerator*denominator
            common.add(count,"exact_ratio_cross_comparisons")
            tighter=difference>0 if side=="lower" else difference<0
            if tighter:
                f[side]=F(numerator,denominator)
                f[side+"_source"]=identity
                f[side+"_tie_count"]=1
                common.add(count,"exact_rational_bound_updates")
            elif difference==0:
                f[side+"_tie_count"]+=1
                common.add(count,"equal_active_bound_observations")
            if f["lower"]>f["upper"]:
                f.update(empty=True,empty_reason="crossed_original_linear_and_box_bounds",
                    empty_witness={"lower_exact":str(f["lower"]),"upper_exact":str(f["upper"]),
                       "lower_source":f["lower_source"],"upper_source":f["upper_source"]})
                common.add(count,"families_refused_by_crossed_bounds")
        common.add(count,"all_original_rows_in_family_analysis")
    need(count.get("all_original_rows_in_family_analysis")==13165
         and count.get("logical_dense_row_coordinate_slots_covered")==1935255,
         "all original rows and all147 coordinate families accounted")
    need(count.get("original_nonzero_row_coordinate_pairs",0)<=1290170
         and count.get("original_nonzero_row_coordinate_pairs",0)
             +count.get("original_zero_row_coordinate_pairs",0)==1935255
         and count.get("exact_ratio_cross_comparisons",0)<=count.get("original_nonzero_row_coordinate_pairs",0),
         "logical dense coverage and actual sparse arithmetic are separately bounded")
    for f in families:
        j=f["coordinate"]
        f["lower_x"]=b[j]+f["lower"]
        f["upper_x"]=b[j]+f["upper"]
        # This is exact cancellation in Fraction, not subtraction of rounded norms.
        f["remaining_radius_squared"]=F(16)-(base["norm2"]-(b[j]-parent[j])**2)
        common.add(count,"exact_coordinate_remaining_radius_derivations")
    common.add(count,"complete_147_linear_family_passes_completed")
    return families

def choose_complete_one_coordinate_family(compiled,base,linear,baseline_words,count,budget):
    """Complete147 family optima; selects one implicit optimum or complete emptiness.
    No model is written here. All nonempty family proposals remain explicit.
    """
    need=common.need
    need(len(linear)==len(baseline_words)==147
         and [f["coordinate"] for f in linear]==list(range(147)),"fixed all147 ordering")
    need(count.get("complete_147_family_selection_calls",0)==0,"single complete analytic enumeration")
    common.add(count,"complete_147_family_selection_calls")
    records=[];winner=None;nonempty=0
    for j,f in enumerate(linear):
        budget("coordinate_F32_family_interval_and_optimum",j)
        common.add(count,"analytic_coordinate_families_considered")
        if f["empty"]:
            records.append({"coordinate":j,"empty":True,"stage":"original_linear_interval",
                "reason":f["empty_reason"],"witness":f["empty_witness"]})
            continue
        feasible=interval.sphere_rank_interval(f["lower_x"],f["upper_x"],
            compiled["parent_exact"][j],f["remaining_radius_squared"],count,budget)
        record={"coordinate":j,"linear_lower_exact":str(f["lower_x"]),
            "linear_upper_exact":str(f["upper_x"]),
            "lower_bound_source":f["lower_source"],"upper_bound_source":f["upper_source"],
            "lower_tie_count":f["lower_tie_count"],"upper_tie_count":f["upper_tie_count"],
            "complete_F32_interval":feasible,"empty":feasible["empty"]}
        if not feasible["empty"]:
            word=interval.objective_optimal_word(base["q0"][j],feasible,baseline_words[j],count)
            value=rn.f32_value(word)
            objective=base["objective"]-(base["b"][j]-base["q0"][j])**2+(value-base["q0"][j])**2
            common.add(count,"full_Q147_objective_scalar_replacements")
            nonempty+=1
            record.update(optimal_storage_word="%08x"%word,optimal_value_exact=str(value),
                          full_squared_L2_from_R3_exact=str(objective),
                          implicit_parameter_hypothesis=True)
            if winner is None or objective<winner["objective"]:
                winner={"coordinate":j,"word":word,"objective":objective,"rank":interval.finite_word_rank(word)}
            # Equal objective deliberately keeps the lowest coordinate ID.
        records.append(record)
    need(count.get("analytic_coordinate_families_considered")==147
         and count.get("implicit_one_coordinate_family_optima",0)==nonempty<=147,
         "full analytic enumeration, not falsely one considered hypothesis")
    need(count.get("auxiliary_direct_rational_RN32_completed",0)<=588
         and count.get("ball_lower_binary_search_steps",0)<=147*32
         and count.get("ball_upper_binary_search_steps",0)<=147*32,
         "all exact auxiliary operations have finite aggregate bounds")
    common.add(count,"complete_147_family_selection_completed")
    return {"families":records,"nonempty_families":nonempty,"winner":winner,
        "support_at_most":1,"complete_original_F32_family_union_analyzed":True,
        "global_full_Q_or_NDU_optimality_claimed":False,
        "all_implicit_family_parameter_hypotheses_reported":True,
        "failed_or_empty_family_union_does_not_authorize_larger_support":True}


def retain_baseline_slacks(compiled,base,count,save,write,output):
    """Retain the newly computed complete13165 baseline slacks; not old summary reuse."""
    common.need(len(base["slacks"])==13165,"complete new baseline slack list")
    parts=[]
    for start in range(0,13165,8192):
        block=base["slacks"][start:start+8192]
        encoded=common.rational_codec.rationals_encode(block)
        common.need(len(encoded)<=12+398*len(block),"same bounded original rational record proof")
        name="BASELINE_ORIGINAL_SLACKS.%02d.rationals"%len(parts)
        item=write(output/name,encoded)
        common.need((output/name).read_bytes()==encoded,"whole stored baseline slack part")
        parts.append(dict(item,first_rational=start,rational_count=len(block)))
        common.add(count,"baseline_slack_rationals_encoded",len(block))
        common.add(count,"baseline_slack_parts_written")
    common.need(len(parts)==2,"fixed two baseline rational parts")
    report={"baseline_slacks_newly_computed":13165,"stored_order":"unchanged original active identity order",
        "parts":parts,"failed_original_indices":base["failed"],
        "expected_failed_binding_matches":base["expected_failed_binding_matches"],
        "full196_parent_norm_squared_exact":str(base["norm2"]),
        "fullQ147_squared_L2_from_R3_exact":str(base["objective"]),
        "does_not_claim_prior_final_gate_retained_all_slacks":True,
        "new_H_body_B_dot_or_Actor_calls":0}
    save("BASELINE_ORIGINAL_SLACK_RESULT.json",report)
    return report
