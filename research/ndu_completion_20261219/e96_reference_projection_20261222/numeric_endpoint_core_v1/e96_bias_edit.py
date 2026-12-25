"""Two explicitly owned bias blocks for the fixed offline E96 model.
No atomic/Native/HIA transaction claim; partial copy failure poisons further candidates.
"""
import hashlib
import numpy as np
import torch
from forward_ledger import need
from pinned_inputs import model_identity, raw

PARAMETERS=("theta.image_refiner__2__bias","theta.image_refiner__0__bias")
WIDTHS=(64,32)


class E96BiasEdit:
    def __init__(self,model,original,proposed):
        self.model,self.original=model,dict(original)
        need(len(self.original)==21 and model_identity(model)==self.original
             and proposed["schema"]=="hepta.e96.robust-vertex.word-slot.v1"
             and proposed["qualified"] is True,"same_baseline_and_independently_verified_E96_slot")
        self.parameters,self.before,self.candidate={},{},{}
        named=dict(model.named_parameters())
        for name,width,prefix in zip(PARAMETERS,WIDTHS,("old","new"),strict=True):
            parameter=named[name];key="parameter::"+name
            need(tuple(parameter.shape)==(width,) and parameter.dtype==torch.float64
                 and parameter.device.type=="cpu" and not parameter.requires_grad and parameter.grad is None,
                 "fixed_CPU_bias_role:"+name)
            original_words=proposed[prefix+"_original_bias_hex"]
            candidate_words=proposed[prefix+"_proposed_bias_hex"]
            need(type(original_words) is type(candidate_words) is list
                 and len(original_words)==len(candidate_words)==width
                 and [float(v).hex() for v in parameter.detach()]==original_words,
                 "same_original_parameter_words:"+name)
            values=np.asarray([float.fromhex(v) for v in candidate_words],dtype=np.float64)
            need(values.dtype.str=="<f8" and np.isfinite(values).all()
                 and [float(v).hex() for v in values]==candidate_words,
                 "canonical_candidate_parameter_words:"+name)
            digest=hashlib.sha256(values.tobytes()).hexdigest()
            need(digest==proposed[prefix+"_candidate_bias_sha256"],"candidate_parameter_SHA:"+name)
            self.parameters[name]=parameter
            self.before[name]=parameter.detach().clone()
            self.candidate[name]=torch.tensor(values,dtype=torch.float64,device="cpu")
        self.expected_candidate=dict(self.original)
        for name in PARAMETERS:
            key="parameter::"+name
            self.expected_candidate[key]=dict(self.original[key],sha256=hashlib.sha256(
                                               raw(self.candidate[name])).hexdigest())
        self.assignments=self.role_attempts=self.copy_attempts=self.copy_returns=0
        self.records=[];self.candidate_observed=False;self.poisoned=False;self.phase="baseline"

    def __call__(self,role):
        event=dict(index=self.role_attempts,role=role,phase_before=self.phase,copies=[],validated=False)
        self.role_attempts+=1;self.records.append(event)
        try:
            need(role in ("baseline","candidate") and not torch.is_grad_enabled()
                 and not self.model.training
                 and not any(p.requires_grad or p.grad is not None for p in self.model.parameters()),
                 "same_frozen_two_block_role")
            named=dict(self.model.named_parameters())
            need(all(named[n] is self.parameters[n] for n in PARAMETERS),"same_owned_parameter_objects")
            current=model_identity(self.model)
            other=lambda table:{k:v for k,v in table.items() if k not in {"parameter::"+n for n in PARAMETERS}}
            need(other(current)==other(self.original),"all_other_nineteen_roles_fixed")
            if role=="candidate":
                need(not self.poisoned and current in (self.original,self.expected_candidate),
                     "no_candidate_after_failure_or_unknown_state")
            elif not self.poisoned:
                need(current in (self.original,self.expected_candidate),"known_state_before_baseline")
            expected=self.before if role=="baseline" else self.candidate
            self.phase="copying_"+role
            for name in PARAMETERS:
                item=dict(parameter=name,attempted=True,returned=False,validated=False)
                event["copies"].append(item);self.copy_attempts+=1
                self.parameters[name].copy_(expected[name])
                item["returned"]=True;self.copy_returns+=1
                need(raw(self.parameters[name])==raw(expected[name]),"exact_two_block_copy:"+name)
                item["validated"]=True
            observed=model_identity(self.model)
            need(observed==(self.original if role=="baseline" else self.expected_candidate),
                 "entire_expected_twenty_one_roles")
            self.assignments+=1;event["validated"]=True;self.phase=role
            if role=="candidate":self.candidate_observed=True
            return observed
        except BaseException as error:
            self.poisoned=True;self.phase="failed"
            event["failure"]=dict(type=type(error).__name__,message=str(error))
            raise

    def candidate_arrays(self):
        need(self.candidate_observed,"complete_candidate_role_observed")
        return {label:self.candidate[name].detach().numpy().copy() for label,name in
                zip(("image_refiner_2_bias","image_refiner_0_bias"),PARAMETERS,strict=True)}

    def report(self):
        return dict(assignments=self.assignments,role_calls_attempted=self.role_attempts,
            assignment_events=list(self.records),parameter_copy_attempts=self.copy_attempts,
            parameter_copy_returns=self.copy_returns,original_identity=self.original,
            candidate_identity=self.expected_candidate if self.candidate_observed else None,
            planned_candidate_identity=self.expected_candidate,current_identity=model_identity(self.model),
            candidate_parameters=list(PARAMETERS),candidate_observed=self.candidate_observed,
            phase=self.phase,poisoned=self.poisoned,optimizer_steps=0,analytic_proposals=1,
            restoration_of_owned_blocks_after_copy_failure_is_allowed=True,
            further_candidates_after_failure_allowed=False,
            atomic_transaction_claimed=False)
