"""Actual adapted seven-action paths, terminal four-media delivery and live factors."""

from dataclasses import asdict
import json
import math
from pathlib import Path
import time
import traceback

import torch

from experiments.multimodal_output_portfolio.joint_hepta_20261029.budget_v3 import ACTIONS, FEES, ServiceBudget, UNIT
from experiments.multimodal_output_portfolio.joint_hepta_20261029.kernel_control_variate_v4 import registered_emission_particle
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model_v3 import ControlContext
from experiments.multimodal_output_portfolio.joint_hepta_20261029.observable_codec_v3 import write_observation
from experiments.multimodal_output_portfolio.joint_hepta_20261029.recursive_hepta_worker_v1 import save_tensors
from proper_joint_data_v1.contract import array_key, array_sha
from policy_features import controlled_features


def require(condition,message):
    if not condition:raise ValueError(message)


def write(path,value):
    with Path(path).open("x") as handle:
        json.dump(value,handle,indent=2,sort_keys=True,allow_nan=False);handle.write("\n")


def complete_path(model,public,particle,directory,operations,mask,*,initial_credits,horizon=3,fixed_actions=None,
                  information_profile="live_state"):
    require(torch.is_grad_enabled(),"This registered score-retaining path uses a separate first-gradient representation")
    require(type(horizon) is int and 0<=horizon<=3 and len(particle["actor_seeds"])==len(particle["core_seeds"])==horizon,
            "Complete independent per-decision owned streams required")
    fixed=None if fixed_actions is None else tuple(fixed_actions)
    require(fixed is None or (1<=len(fixed)<=horizon+1 and fixed[-1]=="stop"
            and all(a in ACTIONS[:-1] for a in fixed[:-1])),"A fixed path needs its exact finite word ending in STOP")
    root=Path(directory);root.mkdir(exist_ok=False)
    address=(mask,particle["index"])
    started,cpu=time.perf_counter(),time.process_time()
    account=ServiceBudget(initial_credits)
    public_pin=tensor_digest(public)
    events,decisions,transitions=[],[],[]
    state=None

    def measured(name,function,step=-1,charge=None):
        nonlocal account
        before=account.receipt()
        if charge is not None:account=account.charge(charge)
        event={"operation":name,"step":step,"service_before":before,"service_after":account.receipt()}
        number=len(events);events.append(event)
        write(root/f"EVENT-{number:02d}-STARTED.json",event)
        operations.record(name,"attempt",(*address,step))
        begin,begin_cpu=time.perf_counter(),time.process_time()
        result=function()
        operations.record(name,"returned",(*address,step))
        event.update(wall_seconds=time.perf_counter()-begin,cpu_seconds=time.process_time()-begin_cpu,status="returned")
        write(root/f"EVENT-{number:02d}.json",event)
        return result

    try:
        state=measured("encode",lambda:model.encode(public),charge="encode")
        encoded_state=state
        initial=save_tensors(root/"INITIAL_STATE.pt",state.tensors())
        require(len(state.shared)==1 and state.steps==state.core_transition_count==0,"Invalid encoded initial state")
        actor_scores,core_scores=[],[]
        stop_packet=stop_aux=None
        for index in range(horizon+1):
            prior=state;prior_pin=tensor_digest(prior.tensors())
            control=ControlContext(remaining=account.remaining*UNIT,initial=account.initial*UNIT,horizon=horizon)
            # This mask depends only on discrete prior actions, freshness, the
            # finite horizon and integer charges, never a learned threshold.
            legal=model.action_mask(prior,control,account.mask())
            forced=index==horizon or int(legal[0].sum())==1
            require(bool(legal[0,ACTIONS.index("stop")]),"The required STOP/delivery reserve was lost")
            stochastic=fixed is None and not forced
            actor_packet=None
            if stochastic:
                operations.record("actor","attempt",(*address,index))
                features,information,feature_packets=controlled_features(model,encoded_state,prior,control,information_profile,
                    tuple(d["selected_action"] for d in decisions))
                logits=model.actor(features)
                require(logits.shape==(1,len(ACTIONS)) and bool(torch.isfinite(logits).all()),"Nonfinite live-state actor logits")
                law=logits.masked_fill(~legal,-torch.inf).log_softmax(-1)
                require(bool(torch.isfinite(law[legal]).all()) and bool((law[legal].exp()>0).all()),
                        "A legal actor choice lost its declared positive support")
                actor_rng=torch.Generator(device="cpu").manual_seed(particle["actor_seeds"][index])
                before_rng=actor_rng.get_state().clone()
                chosen=int(torch.multinomial(law.exp(),1,generator=actor_rng)[0,0])
                selected_score=law[0,chosen]
                actor_scores.append(selected_score)
                actor_packet=save_tensors(root/f"ACTOR-{index:02d}.pt",{
                    "features":features,"logits":logits,"log_probabilities":law,"legal_mask":legal,
                    "selected_index":chosen,"selected_log_probability":selected_score,
                    "rng_before":before_rng,"rng_after":actor_rng.get_state(),
                    "information":information,"information_feature_packets":feature_packets})
                operations.record("actor","returned",(*address,index))
            else:
                action="stop" if fixed is None else fixed[index]
                chosen=ACTIONS.index(action)
                require(not forced or action=="stop","The declared fixed word cannot run past a forced STOP")
                selected_score=state.shared.new_zeros(())
            require(bool(legal[0,chosen]),"An infeasible action cannot silently become STOP")
            action=ACTIONS[chosen]
            core_rng=None
            core_before=None
            if action in ACTIONS[:5]:
                core_rng=torch.Generator(device="cpu").manual_seed(particle["core_seeds"][index])
                core_before=core_rng.get_state().clone()
            state,aux=measured(action,lambda:model.advance(prior,action,public,core_generator=core_rng),index,action)
            require(tensor_digest(prior.tensors())==prior_pin and tensor_digest(public)==public_pin,
                    "A selected transition mutated its original history or public input")
            decision={"index":index,"selected_action":action,"stochastic_actor_draw":stochastic,"forced_STOP":forced,
                      "legal_mask":legal[0].tolist(),"control":asdict(control),"before_state_sha256":prior_pin,
                      "after_state_sha256":tensor_digest(state.tensors()),"actor_packet":actor_packet,
                      "selected_actor_score_hex":float(selected_score.detach()).hex(),"transition":aux["sampled_receipt"],
                      "verification_is_public_consistency_not_private_target_or_future_emission":action=="verify"}
            if action in ACTIONS[:5]:
                require(aux["sampled_receipt"]["sampled_core_executed"] and len(aux["trace"])==model.config["depth"],
                        "Selected content action omitted its complete sampled core")
                core_score=aux["kernel_log_mass"].sum()
                require(bool(torch.isfinite(core_score)),"Nonfinite global-hit score")
                core_scores.append(core_score)
                packet=save_tensors(root/f"CORE-{index:02d}.pt",{"before_state":prior.tensors(),"after_state":state.tensors(),
                    "auxiliary":aux,"rng_before":core_before,"rng_after":core_rng.get_state()})
                transitions.append({"decision_index":index,"action":action,"seed":particle["core_seeds"][index],
                                    "raw":packet,"score_hex":float(core_score.detach()).hex()})
            else:
                require(not aux["trace"] and not aux["sampled_receipt"]["sampled_core_executed"],"Noncontent action consumed a core draw")
                packet=save_tensors(root/("STOPPED_STATE.pt" if action=="stop" else f"VERIFY-{index:02d}.pt"),
                                    {"state":state.tensors(),"auxiliary":aux})
                if action=="stop":stop_packet,stop_aux=packet,aux
                else:
                    require(state.verify_fresh and not state.feedback_external and state.feedback.requires_grad,
                            "Paid public feedback lost its live deterministic generator path")
                    decision["verification_packet"]=packet
            decisions.append(decision);write(root/f"DECISION-{index:02d}.json",decision)
            if action=="stop":break
        require(state.stopped and stop_packet is not None and (fixed is None or [d["selected_action"] for d in decisions]==list(fixed)),
                "Complete terminal action sequence differs")
        emission_rng=torch.Generator(device="cpu").manual_seed(particle["emission_seed"])
        emission_before=emission_rng.get_state().clone()
        raw=measured("decoder",lambda:model.outputs(state))
        decoder=save_tensors(root/"RAW_DECODER.pt",{"decoder_raw":raw,"emission_rng_before":emission_before,
                                                   "emission_seed":particle["emission_seed"]})
        emitted=measured("emission",lambda:registered_emission_particle(raw,emission_rng))
        emission=save_tensors(root/"RAW_EMISSION.pt",{"raw_latents":emitted["raw_latents"],
            "sampled_pre_codec_values":emitted["sampled"],"full_raw_log_probability":emitted["full_raw_log_probability"],
            "media_gaussian_log_probability":emitted["media_gaussian_log_probability"],"text_probabilities":emitted["text_probabilities"],
            "rng_before":emission_before,"rng_after":emission_rng.get_state()})
        recovered,media=measured("delivery",lambda:write_observation(emitted["observation"],root/"media"),charge="delivery")
        require(array_key(recovered)==array_key(emitted["observation"]) and account.phase=="delivered"
                and account.spent==65+sum(FEES[d["selected_action"]] for d in decisions if d["selected_action"]!="stop")
                and account.spent<=initial_credits and tensor_digest(public)==public_pin,"Actual delivery or reserved service ledger differs")
        actor_score=torch.stack(actor_scores).sum() if actor_scores else state.shared.new_zeros(())
        core_score=torch.stack(core_scores).sum() if core_scores else state.shared.new_zeros(())
        require(bool(torch.isfinite(actor_score)) and bool(torch.isfinite(core_score)),"Nonfinite whole stopped prefix")
        receipt={"schema":"hepta.proper-joint.dynamic-policy-cv.path.v1","status":"delivered","particle":particle,
                 "initial_state":initial,"decisions":decisions,"core_transitions":transitions,"stopped_state":stop_packet,
                 "stop_receipt":stop_aux["sampled_receipt"],"decoder":decoder,"emission":emission,
                 "actor_score_hex":float(actor_score.detach()).hex(),"kernel_score_hex":float(core_score.detach()).hex(),
                 "emission_score_hex":float(emitted["full_raw_log_probability"].detach()).hex(),
                 "observation_sha256":array_sha(recovered),"media_sha256":media,"service_account":account.receipt(),
                 "actual_actor_draws":len(actor_scores),"actual_core_transitions":len(core_scores),
                 "actual_verification_decoder_calls":sum(d["selected_action"]=="verify" for d in decisions),
                 "all_policy_clocks_logical_zero":True,"events":events,
                 "wall_seconds":time.perf_counter()-started,"cpu_seconds":time.process_time()-cpu,
                 "logical_budget_is_not_a_physical_deadline":True}
        receipt["information_profile"]="fixed_word" if fixed is not None else information_profile
        receipt["common_original_feature_calls"]=2*len(actor_scores)
        write(root/"PATH.json",receipt)
        factors={"kernel_score":core_score,"actor_score":actor_score,"prefix_score":actor_score+core_score,
                 "media_score":emitted["media_gaussian_log_probability"],"full_emission_score":emitted["full_raw_log_probability"],
                 "head_probabilities":emitted["text_probabilities"],"head_logits":tuple(raw["text"]),
                 "sampled_text":tuple(int(v) for v in recovered["text"])}
        return recovered,factors,receipt,{m:raw[m] for m in ("image","audio","video")},emitted["raw_latents"]
    except BaseException as error:
        if state is not None:save_tensors(root/"FAILED_STATE.pt",state.tensors())
        write(root/"FAILED_PATH.json",{"exception":type(error).__name__,"message":str(error),"traceback":traceback.format_exc(),
              "particle":particle,"service_account":account.receipt(),"completed_decisions":decisions,
              "completed_core_transitions":transitions,"recorded_events":events,"automatic_retry":False})
        raise
