"""Independent Fraction probes; this module does not import the tested grid implementation."""
from saved_error_budget import need, record
from grid_qualification_cases import GRID, EXPECTED

FALSE_FIELDS = ("residual_evidence_verified","original_2048_rows_recomputed",
    "actual_words_formed","actual_endpoints_evaluated","physical_feasibility_claimed")


def probe(rows, integer, work, checkpoint):
    alpha=work.ratio(integer,GRID)
    violations=[]
    for index,row in enumerate(rows):
        checkpoint()
        value=work.add(row["start_lower"],
            work.mul(alpha,work.sub(row["end_lower"],row["start_lower"])))
        if not (value>row["required"] if 1536<=index<2048 else value>=row["required"]):
            violations.append(index)
    return {"integer":integer,"rows":len(rows),"violations":violations}


def empty_reason(name, rows, work):
    if name=="zero_strict_equal":
        row=rows[1536]
        need(row["start_lower"]==row["end_lower"]==row["required"],
             "constant_strict_row_has_no_solution")
        return {"rule":"constant_strict_equality","row":1536}
    if name=="outside_grid":
        row=rows[0]
        need(row["required"]>max(row["start_lower"],row["end_lower"]),
             "affine_maximum_below_requirement")
        return {"rule":"affine_endpoint_upper_below_requirement","row":0}
    need(name=="conflicting_bounds","fixed_empty_oracle")
    left=work.add(rows[0]["start_lower"],rows[1]["start_lower"])
    right=work.add(rows[0]["end_lower"],rows[1]["end_lower"])
    required=work.add(rows[0]["required"],rows[1]["required"])
    need(left==right and left<required,"two_opposing_weak_rows_inconsistent")
    return {"rule":"constant_sum_below_sum_of_requirements","rows":[0,1],
            "constant_sum":record(left),"sum_required":record(required)}


def verify(name, rows, objective, answer, observation, work, checkpoint):
    interval, chosen=EXPECTED[name]
    need(type(answer) is dict and answer["schema"]=="hepta.reference-actual.conditional-segment.v1",
         "same_conditional_answer_schema")
    need(type(answer["interval"]) is list and all(type(v) is int for v in answer["interval"])
         and answer["interval"]==interval,"hand_integer_interval")
    need(answer["certifying_k"]==0 and type(answer["certifying_k"]) is int
         and answer["epsilon"]==[1,512] and answer["eta"]==5
         and answer["physical_radius"]==[1,16] and answer["original_t_k"]==list(range(8))
         and answer["norm"]=="infinity" and answer["alpha_grid_bits"]==20
         and answer["objective_kind"]=="exact_uniform_reference"
         and all(answer[key] is False for key in FALSE_FIELDS),"no_physical_claim_or_changed_profile")
    need(observation["complete"] is True and observation["primary_error"] is None
         and observation["rows_built"]==2049 and type(observation["rows_built"]) is int
         and observation["status"]==answer["status"],"full_grid_observation")
    if chosen is None:
        need(answer["status"]=="no_grid_point_for_given_segment_requirements"
             and answer["alpha"] is None and answer["reference_objective"] is None
             and observation["selected_rows_verified"]==0,"empty_is_not_incomplete_or_global_infeasible")
        return {"empty_reason":empty_reason(name,rows,work),"probes":[]}
    need(answer["status"]=="conditional_segment_requirements_satisfied"
         and observation["selected_rows_verified"]==2049,"full_chosen_grid_recheck")
    alpha=work.saved(answer["alpha"],16384)
    need(alpha==work.ratio(chosen,GRID),"hand_chosen_alpha")
    slope=work.sub(objective[1],objective[0])
    expected_value=work.add(objective[0],work.mul(alpha,slope))
    need(work.saved(answer["reference_objective"],16384)==expected_value,"independent_objective")
    probes=[]
    for point in (interval[0],interval[1]):
        result=probe(rows,point,work,checkpoint)
        need(not result["violations"],"both_closed_integer_edges_satisfy_original_fractions")
        probes.append(result)
    for point in ([interval[0]-1] if interval[0]>0 else [])+([interval[1]+1] if interval[1]<GRID else []):
        result=probe(rows,point,work,checkpoint)
        need(bool(result["violations"]),"neighbor_outside_true_feasible_grid")
        probes.append(result)
    need(chosen==(interval[1] if slope>0 else interval[0]),"positive_negative_zero_objective_choice")
    return {"empty_reason":None,"probes":probes,"objective":record(expected_value),
            "comparison_scope":"Original Fraction rows and adjacent grid points; no tested clipping helper."}
