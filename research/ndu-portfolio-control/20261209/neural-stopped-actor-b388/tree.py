"""Actual adaptive Hepta forks: original actor, legal budget, STOP and delivery."""

from collections import Counter
from dataclasses import asdict
from pathlib import Path
import time

import torch

from common import require,sha,write
from plan import seed_for
from scalar_tree import addresses,first_leaf,prefix_cost,terminal_weights
from policy_features import controlled_features
from experiments.multimodal_output_portfolio.joint_hepta_20261029.budget_v3 import ACTIONS,FEES,UNIT,ServiceBudget
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model_v3 import ControlContext
from experiments.multimodal_output_portfolio.joint_hepta_20261029.kernel_control_variate_v4 import registered_emission_particle
from experiments.multimodal_output_portfolio.joint_hepta_20261029.observable_codec_v3 import write_observation
from experiments.multimodal_output_portfolio.joint_hepta_20261029.recursive_hepta_worker_v1 import save_tensors
from proper_joint_data_v1.contract import array_key,array_sha


def live_copy(value):
    if torch.is_tensor(value):return value.clone()
    if isinstance(value,dict):return {key:live_copy(item) for key,item in value.items()}
    if isinstance(value,list):return [live_copy(item) for item in value]
    if isinstance(value,tuple):return tuple(live_copy(item) for item in value)
    require(value is None or type(value) in (str,int,float,bool),"Unknown complete live state field")
    return value


class StoppedTree:
    def __init__(self,model,protocol,declared,operations,directory):
        self.model,self.protocol,self.case,self.operations=model,protocol,declared,operations
        self.root=Path(directory);self.root.mkdir(exist_ok=False)
        self.counts=Counter();self.events=[];self.actor_factors=[];self.leaves=[];self.last=None
        self.current_state=None;self.encoded=None;self.public=None;self.public_sha=None

    def clone(self,state):
        pin=tensor_digest(state.tensors())
        result=self.model.state_from_tensors(live_copy(state.tensors()))
        require(tensor_digest(state.tensors())==tensor_digest(result.tensors())==pin,
                "A complete child clone changed its original prefix")
        self.counts["complete_state_clone"]+=1
        return result

    def measured(self,name,function,address,before=None,after=None):
        number=len(self.events)
        self.last={"operation":name,"address":list(address),"service_before":before,"service_after":after}
        self.events.append(dict(self.last))
        write(self.root/f"EVENT-{number:04d}-STARTED.json",self.last)
        self.operations.record(name,"attempt",(self.case["case_id"],*address))
        start,cpu=time.perf_counter(),time.process_time()
        result=function()
        self.operations.record(name,"returned",(self.case["case_id"],*address))
        self.counts[name]+=1
        self.events[-1].update(status="returned",wall_seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu)
        write(self.root/f"EVENT-{number:04d}.json",self.events[-1])
        return result

    def decide(self,prior,account,history,address,directory,forced_terminal=False):
        index=len(history)
        self.current_state=prior
        before=tensor_digest(prior.tensors())
        control=ControlContext(remaining=account.remaining*UNIT,initial=account.initial*UNIT,horizon=self.protocol["horizon"])
        legal=self.model.action_mask(prior,control,account.mask())
        require(bool(legal[0,ACTIONS.index("stop")]),"The original STOP/delivery reserve was lost")
        forced=index==self.protocol["horizon"] or int(legal[0].sum())==1
        require(not forced_terminal or forced,"An extra terminal STOP was inserted before the original horizon")
        fixed=self.case["fixed_actions"]
        stochastic=fixed is None and not forced
        actor_packet=None
        if stochastic:
            self.operations.record("actor","attempt",(self.case["case_id"],*address))
            features,information,feature_packets=controlled_features(self.model,self.encoded,prior,control,
                self.protocol["actor_information_profile"],tuple(d["selected_action"] for d in history))
            logits=self.model.actor(features)
            require(logits.shape==(1,len(ACTIONS)) and bool(torch.isfinite(logits).all()),"Invalid original live actor logits")
            law=logits.masked_fill(~legal,-torch.inf).log_softmax(-1)
            require(bool(torch.isfinite(law[legal]).all()) and bool((law[legal].exp()>0).all()),"A legal actor action lost positive support")
            actor_seed=seed_for(self.case,"actor",address)
            generator=torch.Generator(device="cpu").manual_seed(actor_seed)
            before_rng=generator.get_state().clone()
            chosen=int(torch.multinomial(law.exp(),1,generator=generator)[0,0])
            score=law[0,chosen]
            actor_packet=save_tensors(directory/"ACTOR.pt",{"features":features,"logits":logits,
                "log_probabilities":law,"legal_mask":legal,"selected_index":chosen,"selected_log_probability":score,
                "rng_before":before_rng,"rng_after":generator.get_state(),
                "information":information,"information_feature_packets":feature_packets})
            self.actor_factors.append({"address":tuple(address),"family":"actor","log_factor":score,
                "logits":logits,"probabilities":law.exp(),"selected_index":chosen,"legal_mask":legal,
                "seed":actor_seed,"actor_packet":actor_packet,"directory":directory})
            self.operations.record("actor","returned",(self.case["case_id"],*address))
            self.counts["actor"]+=1
        else:
            action="stop" if fixed is None or forced_terminal else fixed[index]
            chosen=ACTIONS.index(action)
            require(not forced or action=="stop","A fixed control attempted to bypass forced STOP")
            score=prior.shared.new_zeros(())
        require(bool(legal[0,chosen]),"An illegal action cannot be replaced by STOP")
        action=ACTIONS[chosen]
        generator=rng_before=core_seed=None
        if action in ACTIONS[:5]:
            core_seed=seed_for(self.case,"core",address)
            generator=torch.Generator(device="cpu").manual_seed(core_seed)
            rng_before=generator.get_state().clone()
        paid=account.charge(action)
        advanced,aux=self.measured(action,lambda:self.model.advance(prior,action,self.public,core_generator=generator),
            (*address,index),account.receipt(),paid.receipt())
        self.current_state=advanced
        require(tensor_digest(prior.tensors())==before and tensor_digest(self.public)==self.public_sha,
                "Action execution changed its prior or immutable public input")
        packet=None
        if action in ACTIONS[:5]:
            require(aux["sampled_receipt"]["sampled_core_executed"] and len(aux["trace"])==self.model.config["depth"],
                    "A content action omitted an original complete Hepta core")
            require(bool(torch.isfinite(aux["kernel_log_mass"].sum())),"Nonfinite retained core score")
            packet=save_tensors(directory/"CORE.pt",{"before_state":prior.tensors(),"after_state":advanced.tensors(),
                "auxiliary":aux,"rng_before":rng_before,"rng_after":generator.get_state()})
        else:
            require(not aux["trace"] and not aux["sampled_receipt"]["sampled_core_executed"],"VERIFY/STOP consumed a core innovation")
            packet=save_tensors(directory/("STOPPED_STATE.pt" if action=="stop" else "VERIFY.pt"),
                {"state":advanced.tensors(),"auxiliary":aux})
            if action=="verify":
                require(advanced.verify_fresh and not advanced.feedback_external and advanced.feedback.requires_grad,
                        "Original paid public feedback contract changed")
        decision={"index":index,"selected_action":action,"stochastic_actor_draw":stochastic,"forced_STOP":forced,
            "legal_mask":legal[0].tolist(),"control":asdict(control),"before_state_sha256":before,
            "after_state_sha256":tensor_digest(advanced.tensors()),"actor_packet":actor_packet,
            "selected_actor_score_hex":float(score.detach()).hex(),"transition":aux["sampled_receipt"],
            "core_seed":core_seed,"native_packet":packet,"native_directory":directory.relative_to(self.root).as_posix(),
            "verification_is_public_consistency_not_private_target_or_future_emission":action=="verify"}
        write(directory/("FORCED_STOP.json" if forced_terminal else "DECISION.json"),decision)
        return advanced,paid,decision

    def deliver(self,state,account,history,address,directory,parent_hash):
        require(state.stopped and account.phase=="stopped","Only an actual stopped state may emit a complete output")
        seed=seed_for(self.case,"emission",address)
        generator=torch.Generator(device="cpu").manual_seed(seed)
        before=generator.get_state().clone()
        raw=self.measured("decoder",lambda:self.model.outputs(state),address)
        decoder=save_tensors(directory/"RAW_DECODER.pt",{"decoder_raw":raw,"emission_rng_before":before,"emission_seed":seed})
        emitted=self.measured("emission",lambda:registered_emission_particle(raw,generator),address)
        emission=save_tensors(directory/"RAW_EMISSION.pt",{"raw_latents":emitted["raw_latents"],
            "sampled_pre_codec_values":emitted["sampled"],"full_raw_log_probability":emitted["full_raw_log_probability"],
            "media_gaussian_log_probability":emitted["media_gaussian_log_probability"],"text_probabilities":emitted["text_probabilities"],
            "rng_before":before,"rng_after":generator.get_state()})
        paid=account.charge("delivery")
        recovered,media=self.measured("delivery",lambda:write_observation(emitted["observation"],directory/"media"),
            address,account.receipt(),paid.receipt())
        require(array_key(recovered)==array_key(emitted["observation"]) and paid.phase=="delivered"
                and paid.spent==65+sum(FEES[row["selected_action"]] for row in history if row["selected_action"]!="stop")
                and 65<=paid.spent<=190 and tensor_digest(self.public)==self.public_sha,"Actual complete path budget/codec differs")
        receipt={"status":"delivered","address":list(address),"observation_sha256":array_sha(recovered),
            "media_sha256":media,"service_account":paid.receipt(),"actual_decisions":history,
            "emission_seed":seed,"decoder":decoder,"emission":emission,
            "all_original_prefix_references_retained":True,"selected_before_private_target":True}
        write(directory/"PATH.json",receipt)
        node={"status":"delivered","address":list(address),"depth":len(address),"children":[],
            "state_sha256":tensor_digest(state.tensors()),"parent_state_sha256":parent_hash,
            "preference":{"income":"0","beta":"1"},"absorbed_no_future_income":True,
            "observation_sha256":receipt["observation_sha256"],"media_sha256":media,
            "path_sha256":sha(directory/"PATH.json"),"service_credits":paid.spent}
        self.leaves.append({"address":tuple(address),"node":node,"observation":recovered,
            "receipt":receipt,"directory":directory,"history":history})
        return node

    def build(self,public):
        require(torch.is_grad_enabled() and not self.leaves and not self.actor_factors,"Use a fresh live qualified tree")
        self.public,self.public_sha=public,tensor_digest(public)
        empty=ServiceBudget(self.protocol["initial_service_credits"]);paid=empty.charge("encode")
        self.encoded=self.measured("encode",lambda:self.model.encode(public),(),empty.receipt(),paid.receipt())
        require(self.encoded.steps==self.encoded.content_revision==self.encoded.core_transition_count==0,"Wrong initial encoder state")
        save_tensors(self.root/"INITIAL_STATE.pt",self.encoded.tensors())

        def visit(current,budget,history,address,directory,parent_hash=None):
            depth=len(address);pin=tensor_digest(current.tensors())
            require(depth==len(history)<3 and not current.stopped,"An absorbed STOP reentered a live preference node")
            node={"status":"complete_active_prefix","address":list(address),"depth":depth,
                "state_sha256":pin,"parent_state_sha256":parent_hash,"children":[],
                "preference":{"income":self.protocol["income"][depth],"beta":self.protocol["beta"][depth]},
                "preference_known_before_child_actions":True,"service_account":budget.receipt()}
            write(directory/"PREDECISION.json",{key:value for key,value in node.items() if key!="children"})
            for index in range(self.case["branching"][depth]):
                following=(*address,index);folder=directory/f"child-{index:02d}";folder.mkdir()
                prior=self.clone(current);save_tensors(folder/"BEFORE_STATE.pt",prior.tensors())
                advanced,account,decision=self.decide(prior,budget,history,following,folder)
                next_history=[*history,decision]
                fee=FEES[decision["selected_action"]]
                extra=0
                if advanced.stopped:
                    child=self.deliver(advanced,account,next_history,following,folder,pin)
                elif depth+1==3:
                    advanced,account,stop=self.decide(self.clone(advanced),account,next_history,following,folder,forced_terminal=True)
                    extra=FEES["stop"]
                    child=self.deliver(advanced,account,[*next_history,stop],following,folder,pin)
                else:
                    child=visit(self.clone(advanced),account,next_history,following,folder,pin)
                child["edge_action_fee"]=fee;child["extra_forced_stop_fee"]=extra
                node["children"].append(child)
                require(tensor_digest(current.tensors())==pin and tensor_digest(self.public)==self.public_sha,
                        "Sibling action/STOP changed a retained parent or input")
            return node

        root=visit(self.clone(self.encoded),paid,[],(),self.root)
        positions=addresses(root)
        require(len(positions)==len(set(positions)) and len(self.actor_factors)==self.counts["actor"]
                and len({row["address"] for row in self.actor_factors})==len(self.actor_factors)
                and all(row["address"] in positions for row in self.actor_factors),"Actor event is missing, repeated or outside actual topology")
        weights=terminal_weights(root)
        require(set(weights)=={leaf["address"] for leaf in self.leaves}
                and len(self.leaves)==self.counts["delivery"]==self.counts["stop"],"Complete stopped output population differs")
        credits=10+prefix_cost(root)
        actual_tariff=sum(FEES[name]*count for name,count in self.counts.items() if name in FEES)
        require(credits==actual_tariff,"Shared-prefix actual execution tariff differs from its true action graph")
        require(self.counts["encode"]==1 and self.counts["emission"]==self.counts["decoder"]==len(self.leaves),"Incomplete encoder/decoder population")
        write(self.root/"TOPOLOGY_BEFORE_TARGET.json",root)
        receipt={"case_id":self.case["case_id"],"actual_counts":dict(self.counts),"actual_complete_outputs":len(self.leaves),
            "actual_core_transitions":sum(self.counts[name] for name in ACTIONS[:5]),"actual_actor_draws":self.counts["actor"],
            "actual_verify_decoders":self.counts["verify"],"actual_execution_tariff":credits,
            "recursive_terminal_weights":[{"address":list(address),"weight":str(mass)} for address,mass in weights.items()],
            "maximum_delivered_path_service_credits":max(leaf["receipt"]["service_account"]["spent_service_credits"] for leaf in self.leaves),
            "first_child_guard_addresses":[list(first_leaf(child)) for child in root["children"]],
            "complete_unique_actor_scores_include_stochastic_STOP":True,"post_STOP_income":"0","post_STOP_beta":"1",
            "private_target_read_by_generator":False,"all_generator_model_parameters_held_fixed":True}
        write(self.root/"TREE_EXECUTION.json",receipt)
        return root,self.leaves,self.actor_factors,receipt
