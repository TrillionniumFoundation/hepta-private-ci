"""Real cached forwards, autoregressive continuation and explicit fault cases."""
import torch
from .controller import BASE_COST, MEMORY_COST, MEMORY_INIT_COST, ControlState, InstrumentedFast, OptionalMemoryController
from .loading import cache_difference, cache_tensors, memory_factory, tensor_digest


class ExplodingFactory:
    def __init__(self):
        self.calls = 0

    def __call__(self):
        self.calls += 1
        raise RuntimeError("predeclared optional construction fault")


class NaNFactory:
    def __init__(self):
        self.calls = 0; self.forward_calls = 0

    def __call__(self):
        self.calls += 1
        def invalid(tokens,state=None):
            self.forward_calls += 1
            return dict(logits=torch.full((1,tokens.shape[1],256),float("nan")),state=poison())
        return invalid


class ForwardFailureFactory(NaNFactory):
    def __call__(self):
        self.calls += 1
        def invalid(tokens,state=None):
            self.forward_calls += 1
            raise RuntimeError("predeclared optional forward fault")
        return invalid


def poison():
    return [(torch.full((1,16),float("nan")),torch.full((1,16),float("nan"))) for _ in range(2)]


def ledger(state):
    return {k:getattr(state,k) for k in ("future_inputs","remaining","consumed_inputs","base_tokens",
        "base_completed_tokens","memory_attempt_tokens","memory_completed_tokens","memory_init_attempts","terminated")}


def short_case(model,values,tolerance):
    tokens=torch.tensor([values],dtype=torch.long); count=len(values); original_state=None
    reference=[]; errors=[]; same=True
    fast=InstrumentedFast(model); factory=ExplodingFactory(); controller=OptionalMemoryController(fast,factory)
    state=ControlState(count,BASE_COST*count); forbidden=poison(); state.memory=forbidden
    for index in range(count):
        part=tokens[:,index:index+1]; expected=model(part,original_state); original_state=expected["state"]
        found,event=controller.step(part,"BASE",state); reference.append(expected["logits"])
        same=same and found is fast.last_result and state.memory is forbidden
        errors.append(dict(index=index,logit_error=float((found["logits"]-expected["logits"]).abs().max()),
            cache_error=cache_difference(state.fast,original_state),event=event))
    whole=model(tokens); whole_error=float((whole["logits"]-torch.cat(reference,dim=1)).abs().max())
    whole_cache_error=cache_difference(whole["state"],original_state)
    passed=(same and all(e["logit_error"]==e["cache_error"]==0 for e in errors)
        and max(whole_error,whole_cache_error)<=tolerance and factory.calls==0
        and controller.memory_forward_attempts==0 and fast.calls==fast.tokens==count
        and state.remaining==state.future_inputs==0)
    return dict(passed=passed,tokens=values,steps=errors,original_result_object_preserved=same,
        one_shot_vs_stream_logit_error=whole_error,one_shot_vs_stream_cache_error=whole_cache_error,
        baseline_calls=count,baseline_token_inputs=count,reference_calls=count+1,reference_token_inputs=2*count,
        memory_constructions=factory.calls,memory_forwards=controller.memory_forward_attempts,ledger=ledger(state),
        final_cache_sha256=tensor_digest(cache_tensors(state.fast)))


def generate(model,prompt,steps,sampling,rng_seed,wrapped):
    rng=torch.Generator(device="cpu").manual_seed(rng_seed); cache=None; trace=[]; outputs=[]
    inputs=torch.tensor([prompt],dtype=torch.long); horizon=len(prompt)+steps-1
    fast=InstrumentedFast(model); factory=ExplodingFactory(); controller=OptionalMemoryController(fast,factory)
    state=ControlState(horizon,BASE_COST*horizon); forbidden=poison(); state.memory=forbidden
    for index in range(steps):
        if wrapped:
            result,event=controller.step(inputs,"BASE",state); cache=state.fast
            same=result is fast.last_result and state.memory is forbidden
        else:
            result=model(inputs,cache); cache=result["state"]; event=None; same=True
        logits=result["logits"][:,-1]
        token=int(torch.argmax(logits,dim=-1)[0]) if sampling=="greedy" else int(
            torch.multinomial(torch.softmax(logits,dim=-1),1,generator=rng)[0,0])
        outputs.append(token)
        trace.append(dict(step=index,input_count=inputs.shape[1],token=token,
            logits_sha256=tensor_digest({"logits":logits}),cache_sha256=tensor_digest(cache_tensors(cache)),
            returned_original_object=same,event=event))
        inputs=torch.tensor([[token]],dtype=torch.long)
    return dict(tokens=outputs,trace=trace,rng_sha256=tensor_digest({"rng":rng.get_state()}),
        memory_constructions=factory.calls,memory_forwards=controller.memory_forward_attempts,
        baseline_calls=fast.calls if wrapped else steps,baseline_token_inputs=fast.tokens if wrapped else horizon,
        ledger=ledger(state) if wrapped else None)


def generation_case(model,prompt,steps,sampling,rng_seed):
    direct=generate(model,prompt,steps,sampling,rng_seed,False)
    wrapped=generate(model,prompt,steps,sampling,rng_seed,True)
    same=all(a["logits_sha256"]==b["logits_sha256"] and a["cache_sha256"]==b["cache_sha256"]
             for a,b in zip(direct["trace"],wrapped["trace"]))
    passed=(same and direct["tokens"]==wrapped["tokens"] and direct["rng_sha256"]==wrapped["rng_sha256"]
        and all(r["returned_original_object"] for r in wrapped["trace"])
        and wrapped["memory_constructions"]==wrapped["memory_forwards"]==0
        and wrapped["baseline_calls"]==steps and wrapped["baseline_token_inputs"]==len(prompt)+steps-1
        and wrapped["ledger"]["remaining"]==wrapped["ledger"]["future_inputs"]==0)
    return dict(passed=passed,prompt=prompt,sampling=sampling,rng_seed=rng_seed,
                direct=direct,wrapped=wrapped,all_step_cache_and_logits_identical=same)


def switch_case(model,classes,config,seed,values,actions,idle):
    count=len(values); active=sum(action=="MEMORY" for action in actions)
    budget=BASE_COST*count+MEMORY_COST*active+MEMORY_INIT_COST+idle
    fast=InstrumentedFast(model); controller=OptionalMemoryController(fast,memory_factory(classes,config,seed))
    state=ControlState(count,budget); reference_fast=None; reference_memory=None; branch=None
    trace=[]; expected_remaining=budget; active_indices=[]; max_effect=0.
    for index,(token,action) in enumerate(zip(values,actions)):
        part=torch.tensor([[token]],dtype=torch.long); expected=model(part,reference_fast)
        reference_fast=expected["state"]; logits=expected["logits"]
        charge=BASE_COST; previous_optional=state.memory
        if action=="MEMORY":
            if branch is None:
                branch=memory_factory(classes,config,seed)(); charge+=MEMORY_INIT_COST
            extra=branch(part,reference_memory); reference_memory=extra["state"]
            logits=logits+.05*extra["logits"]; charge+=MEMORY_COST; active_indices.append(index)
        expected_remaining-=charge
        rng_before=torch.random.get_rng_state().clone()
        found,event=controller.step(part,action,state)
        rng_unchanged=torch.equal(rng_before,torch.random.get_rng_state())
        error=float((found["logits"]-logits).abs().max())
        cache_error=cache_difference(state.fast,reference_fast)
        memory_error=cache_difference(state.memory,reference_memory) if state.memory is not None else 0.
        disjoint=(state.memory is None or not ({x.data_ptr() for x in cache_tensors(state.fast)}
                                              & {x.data_ptr() for x in cache_tensors(state.memory)}))
        if action=="MEMORY":
            max_effect=max(max_effect,float((found["logits"]-expected["logits"]).abs().max()))
        unchanged=(state.memory is previous_optional) if action=="BASE" else True
        passed=(error==cache_error==memory_error==0 and disjoint and unchanged and rng_unchanged
            and event["outcome"]==("base" if action=="BASE" else "memory")
            and state.remaining==expected_remaining and state.remaining>=BASE_COST*state.future_inputs)
        trace.append(dict(index=index,passed=passed,logit_error=error,fast_cache_error=cache_error,
            memory_cache_error=memory_error,cache_storage_disjoint=disjoint,
            base_skipped_optional_cache_unchanged=unchanged,global_rng_unchanged=rng_unchanged,event=event))
    actual=controller.memory_model
    passed=(all(row["passed"] for row in trace) and len(actions)==count and active>0
        and state.remaining==idle and state.future_inputs==0 and fast.calls==fast.tokens==count
        and actual.calls==actual.tokens==active and state.memory_init_attempts==1
        and state.memory_attempt_tokens==state.memory_completed_tokens==active and max_effect>1e-8
        and all(not p.requires_grad for p in actual.model.parameters()))
    return dict(passed=passed,tokens=values,actions=actions,trace=trace,ledger=ledger(state),
        memory_consumed_positions=active_indices,memory_sees_inactive_tokens=False,
        optional_parameters=sum(p.numel() for p in actual.model.parameters()),
        optional_parameter_sha256=tensor_digest(actual.model.state_dict()),max_active_logit_change=max_effect,
        controller_parameters=0,combined_model_parameters=35712,
        fast_recurrent_tensor_bytes=sum(x.numel()*x.element_size() for x in cache_tensors(state.fast)),
        memory_recurrent_tensor_bytes=sum(x.numel()*x.element_size() for x in cache_tensors(state.memory)),
        optional_parameters_frozen=all(not p.requires_grad for p in actual.model.parameters()),
        baseline_calls=fast.calls,baseline_token_inputs=fast.tokens,memory_calls=actual.calls,memory_token_inputs=actual.tokens)


def fault_case(model,kind):
    fast=InstrumentedFast(model)
    factory=(NaNFactory() if kind=="nan" else ForwardFailureFactory() if kind=="forward_exception" else ExplodingFactory())
    controller=OptionalMemoryController(fast,factory); budget=12 if kind=="budget" else 17
    state=ControlState(3,budget); trace=[]; rejected=False
    if kind=="budget":
        try:
            controller.step(torch.tensor([[65]]),"MEMORY",state)
        except ValueError:
            rejected=(fast.calls==factory.calls==0 and state.remaining==12 and state.future_inputs==3 and state.fast is None)
    original=None; retry_rejected=None
    for index,token in enumerate((65,0,255)):
        action="MEMORY" if index==0 and kind!="budget" else "BASE"
        part=torch.tensor([[token]]); expected=model(part,original); original=expected["state"]
        found,event=controller.step(part,action,state)
        trace.append(dict(event=event,logit_error=float((found["logits"]-expected["logits"]).abs().max()),
                          cache_error=cache_difference(state.fast,original),original_object=found is fast.last_result))
        if index==0 and kind!="budget":
            snapshot=(ledger(state),fast.calls,factory.calls,controller.memory_forward_attempts)
            try:
                controller.step(torch.tensor([[0]]),"MEMORY",state)
            except ValueError:
                retry_rejected=snapshot==(ledger(state),fast.calls,factory.calls,controller.memory_forward_attempts)
    expected_outcome="base" if kind=="budget" else "explicit_base_fallback"
    passed=(all(r["logit_error"]==r["cache_error"]==0 and r["original_object"] for r in trace)
        and trace[0]["event"]["outcome"]==expected_outcome and state.remaining==(2 if kind=="exception" else 0)
        and state.future_inputs==0 and not state.terminated and state.base_tokens==state.base_completed_tokens==3
        and state.memory_completed_tokens==0 and (rejected if kind=="budget" else factory.calls==1)
        and controller.memory_forward_attempts==getattr(factory,"forward_calls",0)==int(kind in ("nan","forward_exception"))
        and state.memory_attempt_tokens==int(kind in ("nan","forward_exception"))
        and (kind=="budget" or retry_rejected and trace[0]["event"]["error_type"]==("FloatingPointError" if kind=="nan" else "RuntimeError")))
    return dict(passed=passed,kind=kind,trace=trace,ledger=ledger(state),guard_rejected_before_call=rejected,
                optional_retry_rejected_before_call=retry_rejected,
                optional_forward_calls_observed=getattr(factory,"forward_calls",0),
                memory_constructions_attempted=factory.calls,memory_forward_attempts=controller.memory_forward_attempts)


def baseline_failure_case(model):
    class FailAfterComputed:
        def __init__(self):
            self.calls=0; self.completed=None
        def __call__(self,tokens,state=None):
            self.calls+=1; self.completed=model(tokens,state)
            if self.calls==2:
                raise RuntimeError("predeclared failure after real baseline forward completed")
            return self.completed
    actual=FailAfterComputed(); fast=InstrumentedFast(actual); factory=ExplodingFactory()
    controller=OptionalMemoryController(fast,factory); state=ControlState(3,17)
    first,first_event=controller.step(torch.tensor([[65]]),"BASE",state)
    previous_cache=tensor_digest(cache_tensors(state.fast)); caught=None
    try:
        controller.step(torch.tensor([[0]]),"MEMORY",state)
    except Exception as error:
        caught=dict(type=type(error).__name__,message=str(error))
    after=ledger(state); calls=fast.calls; retries=[]
    for action in ("BASE","MEMORY"):
        rejected=False
        try:
            controller.step(torch.tensor([[255]]),action,state)
        except RuntimeError:
            rejected=True
        retries.append(dict(action=action,rejected=rejected,ledger_unchanged=ledger(state)==after,
                            calls_unchanged=fast.calls==calls))
    passed=(caught is not None and caught["type"]=="RuntimeError" and state.terminated
        and fast.calls==actual.calls==fast.tokens==2 and state.base_tokens==2 and state.base_completed_tokens==1
        and state.remaining==9 and state.future_inputs==1 and state.fast is state.memory is None
        and factory.calls==controller.memory_forward_attempts==state.memory_init_attempts==state.memory_attempt_tokens==0
        and state.last_event["outcome"]=="baseline_failed" and state.last_event["charged"]==4
        and all(r["rejected"] and r["ledger_unchanged"] and r["calls_unchanged"] for r in retries))
    return dict(passed=passed,first_event=first_event,exception=caught,failure_event=state.last_event,
        ledger=after,retries=retries,cache_invalidated=state.fast is state.memory is None,
        first_cache_sha256=previous_cache,failed_completed_cache_sha256=tensor_digest(cache_tensors(actual.completed["state"])),
        actual_baseline_forwards=actual.calls,baseline_attempts=fast.calls,memory_constructions=factory.calls,
        memory_forwards=controller.memory_forward_attempts,fallback_returned=False)


def admission(model):
    rows=[]
    for horizon,budget in ((True,4),(-1,0),(1,True),(1,2**32),(1,3)):
        rejected=False
        try:
            ControlState(horizon,budget)
        except ValueError:
            rejected=True
        rows.append(dict(kind="constructor",horizon=horizon,budget=budget,passed=rejected))
    for values in ([1,2,3,4],[256]):
        fast=InstrumentedFast(model); factory=ExplodingFactory(); state=ControlState(3,12)
        rejected=False
        try:
            OptionalMemoryController(fast,factory).step(torch.tensor([values]),"BASE",state)
        except ValueError:
            rejected=True
        rows.append(dict(kind="input",values=values,passed=rejected and fast.calls==factory.calls==0
                         and state.remaining==12 and state.future_inputs==3))
    return dict(passed=all(r["passed"] for r in rows),cases=rows)
