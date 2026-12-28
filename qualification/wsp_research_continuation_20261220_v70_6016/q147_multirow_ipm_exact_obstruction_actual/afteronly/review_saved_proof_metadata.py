"""AFTER ONLY: bytes, saved JSON fields, label/group counting and saved cost arithmetic.
No model data decoding, coefficients, weights, gaps, solver, Fraction or elimination.
"""
from pathlib import Path
from collections import Counter,defaultdict
from decimal import Decimal
import hashlib,json,re,zipfile,os
R=Path("/home/agent/wsp601614-q147-multirow-ipm-farkas-execution-20261221-v1")
S=R/"work/scientific"
P=Path("/home/agent/wsp601614-q147-multirow-ipm-preparation-20261221-v1")
C=Path("/home/agent/wsp601614-q147-multirow-ipm-closeout-20261221-v1")
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def put(name,v):
    b=(json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    p=C/name
    with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    return {"path":str(p),**pin(b)}
def load(name):return json.loads((S/name).read_bytes())
def positive_hex_string(s):
    return type(s) is str and re.fullmatch(r"0x[0-9a-f]+",s) and any(c!="0" for c in s[2:])
res=load("RESULT.json");entry=load("ENTRY_RESULT.json");index=load("OUTPUT_INDEX.json")
process=json.loads((R/"PROCESS_RECEIPT.json").read_bytes())
cost=load("COST_AND_COUNTS.json");counts=cost["counts"]
selection=load("SOLE_DUAL_SUPPORT_SELECTION.json")
primary=load("PRIMARY_EXACT_REFINEMENT_RESULT.json")
proof=load("INDEPENDENT_FARKAS_RESULT.json")
iteration=load("SOLVER_ITERATION_ACCOUNTING.json")
returned=load("DUAL_SOLVER_RETURN_ORIGINAL.json")
matched=load("MATCHED_DS_BASELINE.json")
same_arrays=load("SAME_DUAL_NUMERICAL_WORDS.json")
axis=load("ORIGINAL_CASE_AXIS.json")
assert res["scientific_completed"] and process["overall_passed"] and process["scientific_completed"]
assert process["child_returncode"]==0 and process["child_launch_attempts"]==1
assert process["collection_complete"] and process["full_scientific_manifest_verified"]
assert process["ending_source_readback_passed"] and not process["timeout"] and not process["unknown_launch_outcome"]
assert not process["errors"] and not res["errors"] and not res["denied_events"] and not res["output_poisoned"]
assert entry["scientific_completed"] and entry["entry_exit_code"]==0 and not entry["errors"] and not entry["runtime_denials"]
assert not cost["phase_overruns"] and all(x["completed"] and not x["phase_CPU_cap_exceeded"] for x in cost["completed_and_partial_stages"])
assert res["report"]["status"]=="EXACT_ORIGINAL_LINEAR_CONTRACT_OBSTRUCTION"
assert res["report"]["selection"]==selection and res["report"]["primary_exact_refinement"]==primary and res["report"]["independent"]==proof
assert returned["fields"]["status"]==0 and returned["fields"]["success"] is True
assert returned["fields"]["nit"]==iteration["public_nit"]==42
assert returned["fields"]["crossover_nit"]==iteration["public_crossover_nit"]==29
assert same_arrays["all_array_descriptors_equal"] and same_arrays["arrays"]==150
assert same_arrays["bytes"]==22106824 and same_arrays["comparison_completed_before_unique_solver"]
assert cost["counts"]==res["counts"]
assert counts["dual_solver_calls_started"]==counts["dual_solver_calls_returned"]==1
assert counts["exact_refinement_started"]==counts["independent_Farkas_checks_started"]==counts["independent_Farkas_checks_completed"]==1
assert all(counts[k]==0 for k in ["new_Actor_calls","new_B_dot_calls","new_DP_calls","new_H_calls","new_RN32_calls","new_candidates","new_forward_calls","new_native_calls","new_reserve_products","new_training_calls","old_opposed_row_scans","old_primal_solver_reruns"])
support=proof["positive_support"]
assert len(support)==99 and support==sorted(set(support))
assert support==selection["selected_original_row_indices"]==primary["original_selected_support"]==primary["exact_positive_support"]
assert not selection["negative_floating_entries"] and not selection["nonfinite_count"] and selection["complete_F64_vector"]
assert selection["strictly_positive_floating_entries"]==99 and selection["signed_or_positive_zeros"]==18446
assert primary["full_column_rank"] and primary["rank"]==primary["columns"]==99
assert primary["remaining_equations_all_zero"] and primary["fixed_first_nonzero_pivot"]
assert not primary["negative_exact_rows"] and not primary["exact_zero_rows_removed_from_same_solution"] and not proof["exact_zero_rows"]
assert proof["normalization_exact"]=="1" and proof["independent_all147_adjoints_zero"]
assert proof["rank_recomputed_by_independent_verifier"] is False
assert proof["candidate_F32_or_Actor_or_global_NDU_conclusion"] is False
for k in ("O","E","D"):
    x=proof["layers"][k]
    assert x["g_sign"]==1 and x["closed_tau_zero_projection_excluded"] and x["positive_tau_excluded"]
    assert positive_hex_string(x["g"]["numerator_hex"]) and positive_hex_string(x["g"]["denominator_hex"])
adjoints=[]
for j in range(147):
    name="EXACT_ADJOINT_%03d.json"%j;v=load(name)
    assert v=={"coordinate":j,"exact":{"numerator_hex":"0x0","denominator_hex":"0x1"}}
    adjoints.append({"name":name,**pin((S/name).read_bytes())})
refs=proof["support_identity_references"]
assert len(refs)==99 and [x["original_row"] for x in refs]==support
pivots=primary["completed_pivots"]
assert len(pivots)==99 and [x["k"] for x in pivots]==list(range(99))
assert len({x["original_equation"] for x in pivots})==99
raw_checks=[]
for j,row in enumerate(support):
    w=load("PRIMARY_WEIGHT_%03d.json"%j)
    a=load("PRIMARY_ORIGINAL_%03d.json"%j)
    b=load("INDEPENDENT_ORIGINAL_%03d.json"%j)
    q=load("EXACT_CONTRIBUTION_%03d.json"%j)
    t=load("BAREISS_PIVOT_%03d.json"%j)
    assert w["support_position"]==a["support_position"]==b["positive_support_position"]==q["weight_record_position"]==j
    assert w["original_row"]==a["source_row"]["ordinal"]==b["source_row"]["ordinal"]==q["original_row"]==row
    assert a["source_row"]==b["source_row"]
    assert b["original_identity_reference"]==q["identity_reference"]==refs[j]["identity_reference"]
    assert q["original_strict"]==a["source_row"]["original_strict"]==refs[j]["original_strict"]
    assert positive_hex_string(w["weight"]["numerator_hex"]) and positive_hex_string(w["weight"]["denominator_hex"])
    assert t["pivot_index"]==j and t["original_equation"]==pivots[j]["original_equation"]
    raw_checks.append({"position":j,"original_row":row,"identical_primary_and_independent_original_record":True,
                       "saved_exact_weight_positive_string":True,"pivot_trace_identity_checked":True})
assert counts["primary_exact_weights_retained"]==counts["independent_exact_weight_records_decoded"]==99
assert counts["independent_original_rows_decoded"]==99 and counts["independent_adjoint_products"]==99*147
assert counts["independent_layer_RHS_products"]==99*3
assert counts["Bareiss_updates"]==counts["Bareiss_exact_divisions"]==565950
assert counts["Bareiss_update_products"]==1131900
assert counts["primary_remaining_equation_checks"]==49
cases={x["ordinal"]:x for x in axis["cases"]}
assert len(cases)==177 and all(x["root"]==0 for x in cases.values())
protocol=json.loads((P/"PROTOCOL_FROZEN.json").read_bytes())
provenance_pin=protocol["inputs"]["identity/ORIGINAL_PROVENANCE.zip"]
provenance=Path(provenance_pin["path"]);pb=provenance.read_bytes()
assert pin(pb)=={k:provenance_pin[k] for k in ("bytes","sha256")}
with zipfile.ZipFile(provenance) as z:
    gate_raw=z.read("constant_gate/RESULT.json")
    gate=json.loads(gate_raw)
assert gate["key"]=="wsp601614-six-root-fixed-terminal-gate-20261221-v1" and gate["scientific_completed"] and gate["constant_gate_passed"]
targets={}
for t in gate["rows"]:
    ordinal,case_id,state,old_action,target=t["identity"]
    assert cases[ordinal]["case_id"]==case_id
    targets[(ordinal,state)]={"ordinal":ordinal,"case_id":case_id,"state":state,"original_E6_action":old_action,"prescribed_target":target}
assert len(targets)==6
roles=Counter();origins=Counter();strictness=Counter();pairs=Counter()
world_rows=defaultdict(set);world_members=Counter();member_pairs=set();old_pairs=set();new_pairs=set()
old_groups=set();rows=[];resolved_memberships=0;new_restore=[];new_preserve=[]
context_originals={}
for item in refs:
    row=item["original_row"];z=item["identity_reference"];role=z["role"]
    roles[role]+=1;strictness[(role,bool(item["original_strict"]))]+=1
    if role=="old_original":
        assert row<13165 and item["original_strict"] is False
        origin=z["origin"];origins[origin]+=1
        cpin=z["membership_context"];cb=(S/cpin["name"]).read_bytes()
        assert pin(cb)=={k:cpin[k] for k in ("bytes","sha256")}
        ctx=json.loads(cb);assert ctx["origin"]==origin and ctx["group_index"]==z["group_index"]
        assert ctx["membership_matches_original_producer"]
        members=ctx["members_as_original_case_ordinal_and_state"]
        assert members and members==[list(x) for x in sorted(set(map(tuple,members)))]
        old_groups.add((origin,z["group_index"]));context_originals[cpin["name"]]=cpin
        target=z["witness"];opponent=z["competitor"];subrole="original_positive_margin_action_protection"
    elif role=="new_root":
        assert 13165<=row<18251
        ordinal=z["ordinal"];state=z["state"]
        assert cases[ordinal]["case_id"]==z["case_id"]
        assert {k:cases[ordinal]["world"][k] for k in ("bytes","sha256")}==z["world_pin"]
        members=[[ordinal,state]];target=z["target"];opponent=z["opponent"]
        assert bool(item["original_strict"])==(opponent<target)
        if (ordinal,state) in targets:
            t=targets[(ordinal,state)];assert target==t["prescribed_target"]
            subrole="one_of_six_prescribed_restorations";new_restore.append({"original_row":row,**t,"opponent":opponent,"strict":item["original_strict"]})
        else:
            subrole="preserve_E6_action_in_fixed_union_root_closure";new_preserve.append(row)
    else:
        raise ValueError("unexpected actual positive-support role "+role)
    mapped=[]
    for ordinal,state in members:
        case=cases[ordinal]
        assert 0<=state<case["states"]
        pair=(ordinal,state);member_pairs.add(pair)
        if role=="old_original":old_pairs.add(pair)
        else:new_pairs.add(pair)
        world_rows[ordinal].add(row);world_members[ordinal]+=1
        resolved_memberships+=1
        mapped.append({"ordinal":ordinal,"case_id":case["case_id"],"state":state,"source_group":case["source_group"],
                       "is_original_root":state==case["root"],"world_pin":{k:case["world"][k] for k in ("bytes","sha256")}})
    pairs[(role,target,opponent)]+=1
    rows.append({"original_row":row,"role":role,"subrole":subrole,"target_or_witness":target,"opponent":opponent,
                 "O_original_strict":item["original_strict"],"original_identity_reference":z,"all_bound_members":mapped,
                 "one_constraint_may_have_multiple_alias_members":role=="old_original"})
assert roles=={"old_original":62,"new_root":37}
assert origins=={0:50,1:12}
box_count=sum(row>=18251 for row in support)
assert box_count==0
assert len(old_groups)==62 and len(context_originals)==62
assert counts["selected_identity_groups_written"]==62
assert counts["selected_identity_group_members_written"]==sum(len(row["all_bound_members"]) for row in rows if row["role"]=="old_original")
root_rows=[{"original_row":r["original_row"],"role":r["role"],"members":[m for m in r["all_bound_members"] if m["is_original_root"]]} for r in rows if any(m["is_original_root"] for m in r["all_bound_members"])]
world_table=[{"ordinal":i,"case_id":cases[i]["case_id"],"source_group":cases[i]["source_group"],
              "support_rows_represented":len(world_rows[i]),"support_member_occurrences":world_members[i]} for i in sorted(world_rows)]
role_worlds={role:sorted({m["ordinal"] for r in rows if r["role"]==role for m in r["all_bound_members"]}) for role in roles}
summary={"positive_support_rows":99,"old_original_rows":62,"old33_origin_rows":50,"fresh16_origin_rows":12,
         "new_root_rows":37,"box_rows":box_count,"old_group_contexts":len(context_originals),
         "old_member_occurrences":sum(len(r["all_bound_members"]) for r in rows if r["role"]=="old_original"),
         "unique_old_world_states":len(old_pairs),"unique_new_world_states":len(new_pairs),
         "all_member_occurrences":resolved_memberships,"unique_world_states_union":len(member_pairs),
         "unique_worlds_union":len(world_rows),"role_worlds":role_worlds,
         "role_world_counts":{k:len(v) for k,v in role_worlds.items()},
         "new_six_restore_support_rows":len(new_restore),"new_preserve_E6_support_rows":len(new_preserve),
         "six_targets_represented":[t for _,t in sorted(targets.items()) if any(t["ordinal"]==r["ordinal"] and t["state"]==r["state"] for r in new_restore)],
         "six_targets_not_in_this_support":[t for _,t in sorted(targets.items()) if not any(t["ordinal"]==r["ordinal"] and t["state"]==r["state"] for r in new_restore)],
         "role_strict_counts":[{"role":r,"strict":s,"rows":n} for (r,s),n in sorted(strictness.items())],
         "action_pair_rows":[{"role":r,"target_or_witness":a,"opponent":b,"rows":n} for (r,a,b),n in sorted(pairs.items())],
         "original_root_state_support_rows":root_rows,"world_table":world_table,
         "all_99_original_row_metadata":rows,
         "six_target_metadata_source":{"archive":provenance_pin,"member":"constant_gate/RESULT.json",**pin(gate_raw)},
         "no_coefficients_weights_or_gaps_recalculated":True,
         "new_role_names_follow_frozen_target_constructor_not_new_action_evaluation":True,
         "not_global_attribution_or_minimum_cardinality_obstruction":True}
semantic_pin=put("SUPPORT_99_SEMANTIC_COMPOSITION.json",summary)
child=Decimal(str(process["child_wait4"]["ru_utime"]))+Decimal(str(process["child_wait4"]["ru_stime"]))
parent=Decimal(process["parent_cpu_increment_ns_after_archive"])/Decimal(1000000000)
dschild=Decimal(str(matched["original_child_wait4"]["ru_utime"]))+Decimal(str(matched["original_child_wait4"]["ru_stime"]))
dsparent=Decimal(matched["original_parent_CPU_after_archive_ns"])/Decimal(1000000000)
saved_cost={"IPM_child_wait4_CPU_seconds":str(child),"IPM_parent_after_archive_CPU_seconds":str(parent),
 "IPM_nonoverlapping_child_plus_parent_CPU_seconds":str(child+parent),
 "IPM_parent_wall_after_archive_seconds":str(Decimal(process["parent_wall_ns_after_archive"])/Decimal(1000000000)),
 "DS_child_wait4_CPU_seconds":str(dschild),"DS_parent_after_archive_CPU_seconds":str(dsparent),
 "DS_nonoverlapping_child_plus_parent_CPU_seconds":str(dschild+dsparent),
 "two_method_arms_nonoverlapping_CPU_seconds":str(child+parent+dschild+dsparent),
 "IPM_worker_CPU_ns":cost["worker_CPU_ns"],"IPM_worker_wall_ns":cost["worker_wall_ns"],
 "IPM_named_phase_CPU_ns":sum(x["CPU_ns"] for x in cost["completed_and_partial_stages"]),
 "IPM_named_phases":cost["completed_and_partial_stages"],
 "worker_and_phases_nested_in_wait4_not_added_again":True,
 "parent_initial_rusage":process["parent_initial_rusage"],"parent_final_rusage":process["parent_final_rusage"],
 "final_rusage_is_prearchive_boundary_not_replacement_for_afterarchive_increment":True,
 "not_total_cost_of_whole_research_program":True}
review={"schema":"Q147-IPM-after-only-saved-proof-metadata-review-v1",
 "status":"COMPLETE_ORIGINALS_AND_SAVED_PROOF_FIELDS_CONSISTENT",
 "scientific_status":res["report"]["status"],"counts":counts,
 "public_solver_counters":iteration,
 "DS_fields_preserved":matched["original_fields"],"saved_cost":saved_cost,
 "actual_raw_work_bytes":process["raw_output_bytes"],"actual_scientific_file_count":len(index["files"])+3,
 "all147_saved_adjoint_records_literal_zero":True,"adjoint_source_pins":adjoints,
 "all99_saved_positive_weight_records_and_source_metadata_consistent":True,
 "support_crosschecks":raw_checks,"support_semantics":semantic_pin,
 "saved_primary_full_column_rank":primary["full_column_rank"],"saved_primary_rank":primary["rank"],
 "independent_rank_reexecution":False,"saved_layer_g_signs":{k:proof["layers"][k]["g_sign"] for k in ("O","E","D")},
 "no_box_rows_in_positive_support":box_count==0,
 "scope":"fixed original exact-linear mixed-strict contract; not whole F64 Actor, value or global NDU",
 "afteronly_target_imports":0,"afteronly_matrix_or_lambda_or_gap_recomputations":0,
 "afteronly_LP_elimination_Actor_DP_calls":0}
rp=put("SAVED_PROOF_COUNTS_AND_COST_REVIEW.json",review)
print(json.dumps({"semantic_file":semantic_pin,"review_file":rp,"summary":{k:v for k,v in summary.items() if k not in ["all_99_original_row_metadata","world_table","action_pair_rows","original_root_state_support_rows","six_target_metadata_source"]},"root_state_rows":root_rows,"action_pairs":summary["action_pair_rows"],"cost":saved_cost},sort_keys=True))

