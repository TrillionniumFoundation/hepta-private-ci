"""One complete adaptive tree before full-Q valuation; no successful subset."""

from fractions import Fraction as F

from common import require,sha,write
from objective import LABELS,build,differentiate
from parity import verify
from scalar_tree import first_leaf
from tree import StoppedTree
from valuation import evaluate
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from experiments.multimodal_output_portfolio.joint_hepta_20261029.recursive_hepta_worker_v1 import validate_model


class Scope:
    def __init__(self,log,prefix):self.log,self.prefix=log,prefix
    def record(self,name,event,address=()):self.log.record(name,event,(self.prefix,*address))


def run(model,declared,p,inputs,table,out,operations,moments,before,buffers,execution,context):
    mask,role=declared["mask"],declared["role"]
    folder=out/(role.lower()+f"-mask-{mask:02d}-rep-{declared['replicate']:02d}");folder.mkdir()
    write(folder/"CASE.json",declared)
    arrays,public=inputs[mask]
    adapter=StoppedTree(model,p,declared,operations,folder/"tree")
    context.update(stage={"case_id":declared["case_id"],"phase":"complete_actual_stopped_tree"},adapter=adapter)
    root,leaves,factors,tree_receipt=adapter.build(public)
    row={"case_id":declared["case_id"],"role":role,"mask":mask,"replicate":declared["replicate"],
         "actual_complete_outputs":len(leaves),"actual_core_transitions":tree_receipt["actual_core_transitions"],
         "actual_encoder_executions":1,"actual_actor_draws":tree_receipt["actual_actor_draws"],
         "actual_verify_decoders":tree_receipt["actual_verify_decoders"],
         "actual_execution_tariff":tree_receipt["actual_execution_tariff"],
         "tree_execution_sha256":sha(folder/"tree"/"TREE_EXECUTION.json"),"autograd_calls":0,"optimizer_updates":0,
         "included_in_primary_moments_and_value_certificate":role=="PRIMARY"}
    interval=None
    if role=="PARITY":
        require(len(leaves)==1 and declared["branching"]==[1,1,1],"Single-path parity produced extra outputs")
        context["stage"]={"case_id":declared["case_id"],"phase":"original_adaptive_whole_path_reference"}
        parity=verify(model,public,declared,adapter.root,leaves[0],folder/"original-reference",
                      Scope(operations,declared["case_id"]+"/reference"),p)
        row.update(parity_sha256=sha(folder/"original-reference"/"PARITY.json"),parity=parity)
        for key,extra in (("actual_complete_outputs","additional_complete_paths"),
                          ("actual_core_transitions","additional_core_transitions"),
                          ("actual_encoder_executions","additional_encoder_executions"),
                          ("actual_actor_draws","additional_actor_draws"),
                          ("actual_verify_decoders","additional_verify_decoders"),
                          ("actual_execution_tariff","additional_execution_tariff")):
            row[key]+=parity[extra]
        row["target_readback_calls"]=0
    else:
        require(len(root["children"])==4 and all(leaf["receipt"]["status"]=="delivered" for leaf in leaves),
                "All actual native outputs must complete before full-Q access")
        selected=[first_leaf(child) for child in root["children"]]
        require(len(set(selected))==4 and [address[0] for address in selected]==list(range(4)),"Target guards are not four independent first clusters")
        by_address={leaf["address"]:leaf for leaf in leaves}
        guard=[{"particle":i,"status":by_address[address]["receipt"]["status"],
                "path_sha256":sha(by_address[address]["directory"]/"PATH.json"),
                "observation_sha256":by_address[address]["receipt"]["observation_sha256"]}
               for i,address in enumerate(selected)]
        context["stage"]={"case_id":declared["case_id"],"phase":"full_target_read_after_all_actual_leaves"}
        operations.record("target_readback","attempt",(declared["case_id"],))
        targets,weights,sampled,target_receipt=table.full_targets(arrays,mask,declared["target_seeds"],guard)
        operations.record("target_readback","returned",(declared["case_id"],))
        write(folder/"TARGETS.json",target_receipt)
        context["stage"]={"case_id":declared["case_id"],"phase":"actual_native_fullQ_recursive_value_and_cluster_risk"}
        interval,valuation=evaluate(root,leaves,targets,weights,p,folder)
        write(folder/"TREE.json",root)
        row.update(native_valuation=valuation,native_valuation_sha256=sha(folder/"VALUATION.json"),
                   native_root_inverse_interval=list(map(str,interval)),target_readback_calls=1,
                   all_actual_leaves_delivered_before_target=True,first_cluster_guard_addresses=list(map(list,selected)))
        if role=="PRIMARY":
            context["stage"]={"case_id":declared["case_id"],"phase":"whole_stopped_finiteJ_actor_objectives"}
            forms,coefficients,objective=build(root,leaves,factors,p)
            primal=F.from_float(float(forms[LABELS[0]].detach()))
            error=max(abs(primal-bound) for bound in interval)
            require(error<=F(1,10**12),"Observed finite stopped-tree primal failed its native outward enclosure gate")
            objective["native_outward_root_interval"]=list(map(str,interval))
            objective["observed_binary64_primal_abs_error_upper"]=str(error)
            write(folder/"OBJECTIVE.json",objective)
            context["stage"]={"case_id":declared["case_id"],"phase":"two_complete_four_block_actor_derivatives"}
            gradients,derivatives=differentiate(forms,coefficients,factors,model,folder,operations,declared["case_id"])
            increment,copied=moments[mask].add(gradients[LABELS[0]],gradients[LABELS[1]])
            write(folder/"MOMENTS_INCREMENT.json",increment)
            row.update(autograd_calls=2,finite_tree_inverse=float(primal),
                       objective_sha256=sha(folder/"OBJECTIVE.json"),gradient_sha256=sha(folder/"GRADIENTS.json"),
                       actual_unique_actor_factors=len(factors),requested_actor_parameter_blocks=4)
            del gradients,copied,forms,coefficients
        else:
            require(not factors and tree_receipt["actual_actor_draws"]==0,"Forced control entered the actor sampling law")
            expected={"MAXIMUM":(16,28,2010,["shared","shared","shared","stop"]),
                      "IMMEDIATE_STOP":(4,0,230,["stop"])}[role]
            require((len(leaves),tree_receipt["actual_core_transitions"],tree_receipt["actual_execution_tariff"])==expected[:3]
                    and all([d["selected_action"] for d in leaf["history"]]==expected[3] for leaf in leaves),
                    "The complete forced maximum/STOP control differs")
            row.update(forced_control_has_no_actor_law_gradient=True,actual_unique_actor_factors=0)
    require(tensor_digest(model.state_dict())==before and tensor_digest(dict(model.named_buffers()))==buffers
            and validate_model(model)==execution and all(parameter.grad is None for parameter in model.parameters()),
            "Qualification changed original model, buffers, forward contract or accumulated gradients")
    row["status"]="complete_registered_case"
    write(folder/"RESULTS.json",row)
    adapter.actor_factors.clear();adapter.leaves.clear()
    context["adapter"]=None
    return row,interval
