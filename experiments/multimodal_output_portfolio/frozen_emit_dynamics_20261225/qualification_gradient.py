"""Four fixed free-coordinate directions and two omitted-state negative controls."""
import math
import numpy as np
from anchor import parameters_digest
from counting import trace_calls,public_counts
from recording import write_json
from settings import FREE_SIZE


def directions():
    result=[]
    for group in range(4):
        vector=np.zeros(FREE_SIZE)
        if group==0:
            vector[:20]=np.cos(np.arange(20)*.37+.2)
        elif group==1:
            vector[28:68]=np.sin(np.arange(40)*.31+.4)
        elif group==2:
            vector[20:28]=np.cos(np.arange(8)*.71-.3)
        else:
            vector[68:]=np.sin(np.arange(10)*.23+.7)
        vector/=np.linalg.norm(vector)
        result.append(vector)
    return result


def run(store,evaluator,base):
    anchor,reference=evaluator.anchor,evaluator.reference
    vector=anchor.free_vector()
    before=parameters_digest(base.full_gradient)
    gradients=base.free_gradient
    rows=[]
    for index,direction in enumerate(directions()):
        analytic=math.fsum(float(a*b) for a,b in zip(gradients,direction))
        for step in (2e-5,7e-6):
            values=[]
            for sign in (-1,1):
                name=f"gradient_direction{index}_h{step:g}_sign{sign:+d}"
                parameters=anchor.parameters_at(vector+sign*step*direction)
                store.journal("before_direction",name=name,direction=index,step=step,sign=sign)
                try:
                    value=evaluator.assess(parameters)
                except Exception as error:
                    store.failure(name+"_failure",error,parameters)
                    raise
                store.assessment(name,value,anchor,reference)
                values.append(value.objective.loss)
            finite=(values[1]-values[0])/(2*step)
            row={"direction":index,"step":step,"analytic_loss_derivative":analytic,
                 "finite_difference":finite,"scaled_error":abs(finite-analytic)/max(1.,abs(finite),abs(analytic))}
            rows.append(row)
            store.journal("direction_result",**row)
    if parameters_digest(base.full_gradient)!=before:
        raise AssertionError("Coordinate masking changed the complete upstream VJP")
    maximum=max(row["scaled_error"] for row in rows)
    write_json(store.root/"DIRECTION_CHECKS.json",{"rows":rows,"maximum_scaled_error":maximum,"tolerance":2e-7})
    if maximum>2e-7:
        raise AssertionError("The original full-VJP restriction failed fixed directional differences")
    controls=[]
    for omission in ("omit_actor_state","omit_visible_kernel_state"):
        with trace_calls(reference,len(evaluator.observed)) as trace:
            gradient,_,diagnostics=reference.adjoint.gradients(
                base.tree,base.objective,anchor.provider,ablation=omission)
        restricted=anchor.restricted_gradient(gradient)
        projections=[math.fsum(float(a*b) for a,b in zip(restricted,d)) for d in directions()]
        errors=[abs(row["finite_difference"]-projections[row["direction"]]) for row in rows]
        control={"omission":omission,"maximum_absolute_error":max(errors),
                 "complete_maximum_absolute_error":max(abs(row["finite_difference"]-row["analytic_loss_derivative"]) for row in rows),
                 "free_gradient_difference_norm":float(np.linalg.norm(restricted-gradients)),
                 "counts":public_counts(trace),"diagnostics":diagnostics}
        controls.append(control)
        np.save(store.root/(omission+"_free_gradient.npy"),restricted,allow_pickle=False)
        store.journal("omission_result",**{k:v for k,v in control.items() if k not in ("counts","diagnostics")})
    write_json(store.root/"OMITTED_CHAIN_CONTROLS.json",controls)
    for control in controls:
        if control["maximum_absolute_error"]<=max(1e-12,10*control["complete_maximum_absolute_error"]):
            raise AssertionError("A predeclared omitted-state negative control was not exposed")
    return {"fixed_directions":4,"step_sizes":2,"finite_difference_comparisons":8,
            "finite_difference_forwards":16,"maximum_scaled_error":maximum,"omitted_state_controls":2}
