"""Actual controller-free Emit3 and frozen-profile sampled dynamic execution."""
from types import SimpleNamespace
import numpy as np
from anchor import validate_observed
from counting import trace_calls,public_counts
from settings import CAP


def emit_forward(anchor,reference,parameters,observed):
    anchor.validate(parameters)
    validate_observed(observed,reference)
    with trace_calls(reference,len(observed)) as trace:
        try:
            prepared=reference.dep.physical.prepare(parameters,observed,anchor.mean)
            state=reference.dep.q.initial_state(prepared.parameters["body"],prepared.encoded,
                                                prepared.parameters["adapter"])
            features=reference.dep.physical.readout(state)
            outputs=features @ parameters["head_w"]+parameters["head_b"]
            if not np.isfinite(outputs).all():
                raise FloatingPointError("Nonfinite paired output head")
        except Exception as error:
            error.call_prefix=public_counts(trace)
            error.trace=trace
            raise
    ledger={"encoder_initial_examples":len(observed),"paired_head_examples":len(observed),
            "actor_examples":0,"innovation_kernel_examples":0,"qvi_tick_examples":0,
            "units_per_example":3}
    return SimpleNamespace(prepared=prepared,state=state,readout=features,outputs=outputs,
                           ledger=ledger,calls=public_counts(trace),target_law_consumed=False)


def sampled(anchor,reference,parameters,observed,*,actor_uniforms,result_uniforms):
    anchor.validate(parameters)
    validate_observed(observed,reference)
    if observed.shape!=(1,64):
        raise ValueError("The inherited lazy runtime takes exactly one request")
    return reference.runtime.run(parameters,observed,anchor.mean,anchor.signal,
        actor_uniforms=actor_uniforms,result_uniforms=result_uniforms,budget=CAP)
