"""Predetermined operation counts, compared to the observed ledger after completion."""
def row(count,returned=None,failed=0):
    returned=count if returned is None else returned
    return {"requested":count,"attempted":count,"returned":returned,
            "failed":failed,"refused_before_call":0}

def expected_calls():
    result={}
    roles={
        "reference":{"tree_forward":2,"input_forward":2,"q_initial":2,
            "composed_forward":22,"readout_forward":22,"actor":22,
            "kernel_forward":10,"q_rollout":20,"q_step":320,
            "emit_all":2,"compose":22,"serialize":88,"decode":88},
        "schedule":{"build_schedule":1},
        "online":{"online_inference":22,"online_admit":22,"input_forward":22,
            "q_initial":22,"actor_boundary_features":58,"actor":58,
            "action_draw":41,"kernel_forward":36,"innovation_draw":36,
            "selected_driver_input":36,"q_rollout":36,"q_step":576,
            "composed_forward":22,"readout_forward":22,"compose":22,
            "serialize":88,"decode":88},
        "comparison":{"compare_retained":22}}
    for phase,counts in roles.items():
        result.update({phase+":"+name:row(count) for name,count in counts.items()})
    result["pure:cdf_control"]=row(20,9,11)
    for name in ("online_inference","online_admit"):result["prephysics:"+name]=row(4,0,4)
    return result

EXPECTED_TOTALS={"input_forward":24,"q_initial":24,"composed_forward":44,
    "readout_forward":44,"actor":80,"kernel_forward":46,"q_rollout":56,
    "q_step":896,"compose":44,"serialize":176,"decode":176}

def report(meter,comparisons,groups):
    actual=meter.record();wanted=expected_calls()
    totals={name:sum(count["returned"] for key,count in actual["calls"].items()
                    if key.split(":",1)[1]==name) for name in EXPECTED_TOTALS}
    checks={"exact_operation_rows":actual["calls"]==wanted,
        "retention_acknowledgements":actual["retained_by_role"]==
            {key:value["returned"] for key,value in wanted.items() if value["returned"]},
        "no_logging_error":actual["logging_errors"]==[],
        "no_open_calls":actual["open_call_ids"]==[],
        "no_adjoint_or_scalar_arithmetic":actual["arithmetic"]=={},
        "physical_totals":totals==EXPECTED_TOTALS,
        "actor_mode_counters":actual["actor_modes_after_complete_retention"]==
            {"nontrivial":46,"forced_metadata":34},
        "all_22_same_N1_comparisons":len(comparisons)==22 and all(r["passed"] for r in comparisons),
        "six_fixed_control_groups":len(groups)==6 and all(r["passed"] for r in groups),
        "control_cases":sum(r["cases"] for r in groups)==24,
        "control_rejections":sum(r["rejections"] for r in groups)==15}
    return {"passed":all(checks.values()),"checks":checks,"actual":actual,"expected":wanted,
        "actual_returned_totals":totals,"reference_cost_included":True,
        "complete_modality_head_examples":4*totals["composed_forward"],
        "nontrivial_actor_forward_examples":actual["actor_modes_after_complete_retention"]["nontrivial"],
        "forced_actor_metadata_examples":actual["actor_modes_after_complete_retention"]["forced_metadata"],
        "actor_implementation_counts_are_not_declared_fee_units":True,
        "new_fulltree_references":2,"online_requests":22,
        "new_score_target_bank_C0_VJP_foundation_calls":0,
        "operation_counts_not_universal_instruction_counts":True}
