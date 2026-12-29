"""One paid N=1 reference pair, then twenty-two actual prefix executions."""
import natural400_core as core
from nop_inputs import Inputs
from nop_meter import Patch
from nop_online import infer
from nop_schedule import build
from nop_compare import compare
from nop_controls import run as controls
from nop_counts import report

def run(inputs,meter):
    if type(inputs) is not Inputs or inputs.bank_index!=8:
        raise TypeError("Fixed original row0/index8 N=1 inputs")
    meter.keep("original_N1_inputs",inputs)
    comparisons=[];inferences=[];references={};emissions={};reference_captures={}
    with Patch(meter):
        groups=controls(inputs,meter)
        meter.keep("complete_fixed_control_groups",groups)
        for static,label in ((True,"static15"),(False,"dynamic_cap52")):
            meter.phase="reference";meter.case=label
            tree=core.forward(inputs.owner,inputs.embedding,(inputs.packet,),inputs.kernel,static=static)
            tree_capture=meter.keep("fresh_N1_"+label+"_tree",tree)
            output=core.emit_all(tree)
            emission_capture=meter.keep("fresh_N1_"+label+"_all_emissions",output)
            reference_captures[label]={"tree":tree_capture,"emissions":emission_capture}
            references[static]=tree;emissions[static]=output
        meter.phase="schedule";meter.case="presealed_coverage"
        schedules=meter.call("build_schedule",build,references[False])
        schedule_capture=meter.keep("all_explicit_draw_streams_before_online",schedules)
        plans=({"case":"static15","expected_path":(),"uniforms":(),"static":True},)+tuple(
            {**item,"static":False} for item in schedules)
        for plan in plans:
            meter.phase="online";meter.case=plan["case"]
            request={"owner":inputs.owner,"kernel":inputs.kernel,"embedding":inputs.embedding,
                "packet":inputs.packet,"uniforms":plan["uniforms"],"static":plan["static"],
                "no_reference_or_expected_history_passed_to_infer":True}
            meter.keep("online_request_"+plan["case"],request)
            actual=meter.call("online_inference",lambda:infer(inputs.owner,inputs.embedding,
                inputs.packet,inputs.kernel,plan["uniforms"],static=plan["static"],meter=meter))
            capture=meter.keep("complete_online_"+plan["case"],actual)
            inferences.append({"case":plan["case"],"capture":capture,"history":actual.history,
                "static":actual.static,"used_uniforms":actual.used_uniforms,
                "declared_cost":actual.declared_cost})
            meter.phase="comparison";meter.case=plan["case"]
            row=meter.call("compare_retained",compare,actual,references[plan["static"]],
                          emissions[plan["static"]],plan["expected_path"])
            meter.keep("comparison_"+plan["case"],row);comparisons.append(row)
            if not row["passed"]:raise AssertionError("Actual online/reference retained words differ")
    counts=report(meter,comparisons,groups)
    meter.keep("actual_counts_before_final_assert",counts)
    result={"passed":counts["passed"],"control_groups":groups,
        "fresh_reference_nodes":{"static":1,"dynamic":21},"reference_captures":reference_captures,
        "schedule_capture":schedule_capture,
        "requests":tuple(inferences),"comparisons":tuple(comparisons),
        "counts":counts,"input_identity":inputs.original_observation_identity,
        "owner_identity":inputs.owner.identity,"kernel_identity":inputs.kernel.source_id,
        "packet_identity":inputs.packet.identity,"bank_index":8,
        "new_bank_reads":0,"new_targets":0,"new_scores":0,"new_C0_calls":0,
        "new_reverse_calls":0,"new_foundation_forwards":0,
        "no_N8_head_word_equality_claim":True,
        "qualified_scope":"Explicit F64 selected-prefix semantics on one exposed N=1 input; not fresh generalization or continuous-RNG exactness."}
    meter.keep("complete_qualification_before_assert",result)
    if not counts["passed"]:raise AssertionError("Complete observed count/retention gate differs")
    return result
