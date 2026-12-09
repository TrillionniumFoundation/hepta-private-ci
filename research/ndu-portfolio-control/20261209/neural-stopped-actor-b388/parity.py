"""Original complete adaptive path replay for each branching111 control."""

import torch

from common import require,sha,write
from plan import old_particle
from policy_path import complete_path
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest


def load(path):
    return torch.load(path,map_location="cpu",weights_only=True)


def verify(model,public,declared,tree_directory,leaf,destination,operations,protocol):
    require(declared["role"]=="PARITY" and declared["branching"]==[1,1,1],"Only single-path controls may replay old streams")
    observed,factors,reference,means,raw=complete_path(model,public,old_particle(declared["mask"]),destination,
        operations,declared["mask"],initial_credits=protocol["initial_service_credits"],horizon=protocol["horizon"],
        information_profile=protocol["actor_information_profile"])
    comparisons={}
    def equal(name,left,right):
        one,two=tensor_digest(left),tensor_digest(right)
        require(one==two,"Original adaptive whole-path tensor parity differs: "+name)
        comparisons[name]=one
    equal("complete_encoded_state",load(tree_directory/"INITIAL_STATE.pt"),load(destination/"INITIAL_STATE.pt"))
    actual,original=leaf["history"],reference["decisions"]
    require(len(actual)==len(original),"Original random STOP length differs")
    fields=("index","selected_action","stochastic_actor_draw","forced_STOP","legal_mask","control",
            "before_state_sha256","after_state_sha256","selected_actor_score_hex","transition",
            "verification_is_public_consistency_not_private_target_or_future_emission")
    for left,right in zip(actual,original,strict=True):
        index=left["index"]
        require(all(left[key]==right[key] for key in fields),"Original complete action/clock/mask/history differs")
        native=tree_directory/left["native_directory"]
        if left["stochastic_actor_draw"]:
            equal(f"full_actor_packet_{index}",load(native/"ACTOR.pt"),load(destination/f"ACTOR-{index:02d}.pt"))
        action=left["selected_action"]
        if action in ("shared","image","audio","video","text"):
            equal(f"full_core_packet_{index}",load(native/"CORE.pt"),load(destination/f"CORE-{index:02d}.pt"))
        elif action=="verify":
            equal(f"full_verify_packet_{index}",load(native/"VERIFY.pt"),load(destination/f"VERIFY-{index:02d}.pt"))
        else:
            equal("full_stopped_state",load(native/"STOPPED_STATE.pt"),load(destination/"STOPPED_STATE.pt"))
    for filename in ("RAW_DECODER.pt","RAW_EMISSION.pt"):
        equal(filename,load(leaf["directory"]/filename),load(destination/filename))
    equal("decoded_native_observation",leaf["observation"],observed)
    for field in ("status","observation_sha256","media_sha256","service_account"):
        require(reference[field]==leaf["receipt"][field],"Original complete native delivery differs: "+field)
    result={"status":"passed","mask":declared["mask"],"case_id":declared["case_id"],
        "original_path_sha256":sha(destination/"PATH.json"),"candidate_path_sha256":sha(leaf["directory"]/"PATH.json"),
        "exact_tensor_tree_equalities":comparisons,"actual_selected_actions":[d["selected_action"] for d in actual],
        "additional_complete_paths":1,"additional_encoder_executions":1,
        "additional_core_transitions":reference["actual_core_transitions"],"additional_actor_draws":reference["actual_actor_draws"],
        "additional_verify_decoders":reference["actual_verification_decoder_calls"],"additional_media_files":4,
        "additional_execution_tariff":reference["service_account"]["spent_service_credits"],
        "actor_and_core_derivatives_not_detached_for_forward":True,"autograd_calls":0,
        "targets_read":0,"original_stochastic_actor_law_preserved":True}
    write(destination/"PARITY.json",result)
    del factors,means,raw
    return result
