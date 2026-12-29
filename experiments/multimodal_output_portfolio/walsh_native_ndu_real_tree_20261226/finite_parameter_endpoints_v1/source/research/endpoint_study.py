"""Pure16 first, then exactly three paid endpoints using a saved complete VJP."""
import numpy as np
import qvi_batch as q
import ndu_weighted_driver as driver
import hcsn_weighted_adapter as old_adapter
import natural400_walsh_core as core
import natural400_objective_walsh_native as objective
import walsh_tree_parameters as parameters
from natural400_common import owned
from nobj_support import Patch
from native_walsh_entry import NativeWalshScope
from walsh_tree_study import Meter,_bind,check
from walsh_tree_inputs import load
import endpoint_recovery
import endpoint_proposals as proposals
from endpoint_fee import fee_forward_check
import scalar_matrix

EXPECTED = {"scalar_predicate":20,"restore_compact_input":1,"restore_completed_baseline":1,"fixed_parameter_direction":1,"projected_parameter_owner":3,"continuous_leaf_extension":3,"candidate_fee_once_check":3,"candidate_saved_return_gate":3,"select_completed_menu":1,"walsh_core_owner":3,"walsh_initial_owner":3,"input_owner":3,"head_owner":3,"tree_forward":3,"input_forward":3,"walsh_initial_forward":3,"walsh_project":3,"walsh_work":3,"readout_forward":63,"composed_forward":63,"actor":63,"kernel_forward":30,"q_rollout":60,"q_step":960,"native_objective_independent":3,"c0_forward":30}
TOTAL = 1335

def counts(meter):
    actual={}
    for key,row in meter.calls.items():
        name=key.split(":",1)[1]
        if name in actual:raise ValueError("One fixed phase per named operation")
        actual[name]=dict(row)
    failures=[]
    if set(actual)!=set(EXPECTED):failures.append({"role_membership":sorted(actual)})
    for name,n in EXPECTED.items():
        row=actual.get(name,{})
        if any(row.get(k)!=n for k in ("requested","attempted","returned")) or any(
           row.get(k)!=0 for k in ("failed","refused_before_call")):
            failures.append({"role":name,"expected":n,"actual":row})
    for key,row in meter.calls.items():
        if meter.retained_by_role.get(key,0)!=row["returned"]:
            failures.append({"incomplete_retention":key})
    commands={}
    for row in meter.native_rows:
        if row.get("operation")=="native_numeric" and row.get("phase")=="request":
            k=row["command"];commands[k]=commands.get(k,0)+1
    if commands!={"HELLO":1,"LINEARIZE":60,"QUIT":1}:failures.append({"native":commands})
    ends=[r for r in meter.native_rows if r.get("operation")=="native_worker_terminal"]
    if len(ends)!=1 or ends[0].get("exit_code")!=0 or ends[0].get("failed") or ends[0].get("stdout_tail_hex") or ends[0].get("stderr_hex"):
        failures.append({"native_terminal":ends})
    measured={"c0_scalar_forwards_returned":60,"c0_scalar_reverses_returned":0,
      "qvi_step_examples_returned":1920,"complete_head_examples_returned":126,
      "complete_tree_examples_returned":6}
    for key,n in measured.items():
        if meter.measured.get(key)!=n:failures.append({"measured":key,"actual":meter.measured.get(key)})
    if meter.stack or meter.logging_errors:failures.append({"ledger_not_closed":True})
    return {"passed":not failures,"mismatch":failures,"expected_calls":EXPECTED,
       "actual_calls":actual,"total_expected":TOTAL,
       "total_returned":sum(r["returned"] for r in actual.values()),
       "native_commands":commands,"measured":dict(meter.measured),
       "new_gradient_or_FD_or_old_qualification_runs":0,
       "pure_predicate_actual_returns":12,"pure_expected_refusals":8,
       "pure_envelope_returns":20}

def run(meter,input_binding,baseline_binding,build_binding,output,source_manifest_sha256):
    meter.phase="pure_scalar16";meter.case="before_original_numeric_input"
    pure=scalar_matrix.run(meter)
    meter.phase="retained_input";meter.case="same_successful_N2_baseline"
    fixture=meter.call("restore_compact_input",lambda binding,out:load(
       binding,out,lambda row:meter.snapshot("original_input_read",row)),input_binding,output)
    anchor=meter.call("restore_completed_baseline",lambda binding,f,out:endpoint_recovery.load(
       binding,f,out,lambda row:meter.snapshot("baseline_original_read",row)),
       baseline_binding,fixture,output)
    meter.phase="fixed_parameter_endpoint";meter.case="fixed_three_steps"
    values=parameters.from_owner(fixture["owner"])
    direction=meter.call("fixed_parameter_direction",proposals.direction,values,anchor["gradient"])
    fee=owned(np.array((1/2000,2/2000),dtype="<f8"))
    adapter=old_adapter.HcsnWeightedAdapter(q,driver)
    reports=[];candidate_parameters=[]
    with Patch(meter,adapter) as patch:
        _bind(patch)
        with NativeWalshScope(meter,patch,build_binding,before_compute=meter.store.gate) as native:
            for i,step in enumerate(proposals.STEPS,1):
                meter.case="fixed_endpoint_%d"%i
                proposal=meter.call("projected_parameter_owner",proposals.proposal,values,direction,step)
                owner=proposal["owner"]
                tree=core.forward(owner,fixture["embedding"],fixture["packets"],fixture["kernel"],
                    source_manifest_sha256=source_manifest_sha256,qualification_initial_fee=fee)
                gross=meter.call("continuous_leaf_extension",proposals.extension,tree,fixture,anchor)
                obj=objective.evaluate_independent_inputs(tree,gross,fixture["moments"],native.adapter,
                    retain_c0=meter.c0_retainer(),native_profile=True)
                cost=meter.call("candidate_fee_once_check",fee_forward_check,obj,tree)
                check(meter,"candidate_%d_complete_fee"%i,cost)
                report=meter.call("candidate_saved_return_gate",proposals.compare_endpoint,
                    anchor["baseline_value"],obj,owner,cost,step)
                reports.append(report);candidate_parameters.append(proposal["parameters"])
                meter.keep("candidate_%d_complete_endpoint"%i,
                    {"report":report,"fee":cost,"owner":owner,"gross":gross,
                     "fixed_moments":fixture["moments"],"raw_root":obj.values[()],
                     "net_context":obj.context_values,"net_root":obj.recursive_ndu})
                del tree,obj,owner,proposal,gross
            menu=meter.call("select_completed_menu",proposals.select,
                anchor["baseline_owner"],anchor["baseline_value"],tuple(reports))
    chosen=values if menu["selected_index"]==0 else candidate_parameters[menu["selected_index"]-1]
    selected_capture=meter.keep("proposed_research_parameter_words",
        {"parameters":chosen,"parameter_identity":parameters.identity(chosen),
         "menu":menu,"production_adopted":False})
    matrix=counts(meter);check(meter,"complete_endpoint_work",matrix)
    result={"schema":"ndu.walsh-native-endpoint.result.v1","passed":True,
      "source_manifest_sha256":source_manifest_sha256,"pure_scalar16":pure,
      "baseline":{"owner":anchor["baseline_owner"],"recursive_ndu":anchor["baseline_value"],
         "independent_moment_diagnostic":anchor["baseline_moment_diagnostic"],
         "evidence":anchor["evidence"],"original_fee_check":anchor["original_fee_check"],
         "original_single_chain":anchor["original_single_chain"]},
      "direction_diagnostics":direction["diagnostics"],"steps":proposals.STEPS,
      "saved_return_margin":proposals.GAIN_MARGIN,"menu":menu,
      "proposed_parameter_capture":selected_capture,"complete_counts":matrix,
      "scope":{"parameter_blocks":20,"parameter_words":826119,"new_dynamic_trees":3,
         "new_VJP":0,"reused_authenticated_complete_VJP":1,
         "embedding_missing_and_public_packets_frozen":True,
         "kernel_parameters_frozen":True,"preference_map_frozen":True,
         "continuous_leaf_anchor_and_coefficients_frozen":True,
         "declared_extra_initial_fee":(1/2000,2/2000),
         "new_hard_codec_or_target_or_eval_calls":0,"new_compile_runs":0,
         "whole_graph_outward_or_hard_CE_certificate":False,
         "fixed_M_is_independent_diagnostic_only":True,
         "calibrated_hardware_cost":False,"training_updates_committed":0,
         "production_adopted":False,"authority":"DENY_ALL"}}
    meter.keep("complete_endpoint_result_return_before_assert",result)
    return result
