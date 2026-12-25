"""Predeclared full external VJP differences, including separate baseline input."""
import math
import time
import numpy as np
from counting import trace_calls,public_counts
from recording import write_json
from external_objective import evaluate
from external_adjoint import gradients,ABLATIONS
from baseline_ce_pullback import input_pullback
from qualification_gradient import directions as original_free_directions

STEPS=(2e-5,7e-6)
TOLERANCE=2e-7

def dot(full,input_bar,pd,xd):
    return math.fsum(float(np.sum(full[k]*v)) for k,v in pd.items())+float(np.sum(input_bar*xd))

def normalize(x):
    norm=float(np.linalg.norm(x))
    if not math.isfinite(norm) or norm<=0:raise ValueError("A fixed direction vanished")
    return x/norm

def directions(parameters,observed,reference):
    rows=[]
    for index,(name,value) in enumerate(parameters.items()):
        a=np.arange(value.size).reshape(value.shape)
        rows.append((name,{name:normalize(np.sin(.31*a+.17*(index+1))+
                                         .3*np.cos(.19*a-.11))},np.zeros_like(observed)))
    for index,v in enumerate(original_free_directions()):
        body=np.zeros(76);body[:68]=v[:68]
        rows.append(("free78_"+str(index),{"body":body,"driver_raw":v[68:].reshape(2,5)},
                     np.zeros_like(observed)))
    for index in range(2):
        a=np.arange(observed.size).reshape(observed.shape)
        x=np.sin(.23*a+.4*index)+.2*np.cos(.37*a-.5)
        x[:,reference.core.MISSING]=0
        rows.append(("observed_"+str(index),{},normalize(x)))
    if len(rows)!=15:raise AssertionError("The fixed direction count changed")
    return rows

def direct(store,reference,anchor,parameters,observed,name):
    store.journal("before_external_fd_forward",name=name)
    started=time.perf_counter();tree=None
    with trace_calls(reference,len(observed)) as trace:
        try:
            tree=reference.core.forward(parameters,observed,anchor.mean,anchor.signal)
            objective=evaluate(reference,tree,anchor.provider.bind(observed))
        except Exception as error:
            from assessment import AttemptFailure
            wrapped=AttemptFailure(error,trace,tree)
            store.failure(name+"_failure",wrapped,parameters);raise wrapped from error
    duration=time.perf_counter()-started
    # Terminal integration is the same root law; the bypass pays exactly three.
    leaf=objective.leaves[()].value
    score=-reference.core.ETA*leaf
    m=float(score.max())
    baseline=(m+math.log(math.fsum(math.exp(float(s)-m) for s in score)/len(score)))/4+3*.0005
    directory=store.root/name;directory.mkdir()
    np.savez_compressed(directory/"parameters_input.npz",observed=observed,**parameters)
    np.savez_compressed(directory/"tree_outputs.npz",
        **{str(i)+"_state":node.state.flat() for i,node in enumerate(tree.nodes.values())},
        **{str(i)+"_outputs":node.outputs for i,node in enumerate(tree.nodes.values())},
        terminal_weights=objective.terminal_weights,log_path_mass=objective.log_path_mass,
        physical_values=objective.physical_values)
    write_json(directory/"result.json",{"loss":objective.loss,"baseline_loss":baseline,
        "wall_seconds":duration,"calls":public_counts(trace),
        "scope":"mathematical full-nine-block derivative qualification, not admitted restricted training"})
    store.journal("after_external_fd_forward",name=name,wall_seconds=duration)
    return objective.loss,baseline,duration

def finite(store,reference,anchor,p,x,pd,xd,name,h):
    vals=[]
    for sign in (-1,1):
        shifted={k:v+sign*h*pd.get(k,0.) for k,v in p.items()}
        vals.append(direct(store,reference,anchor,shifted,x+sign*h*xd,
                           name+f"_h{h:g}_s{sign:+d}"))
    return (vals[1][0]-vals[0][0])/(2*h),(vals[1][1]-vals[0][1])/(2*h),[r[2] for r in vals]

def run(store,anchor,reference,base):
    p,x=base.parameters,base.tree.observed
    full=base.named_gradients["external"];xb=base.named_input_bars["external"]
    with trace_calls(reference,len(x)) as trace:
        baseline_loss,bp,bx,bd=input_pullback(reference,anchor,base.tree,base.external_objective)
    baseline_counts=public_counts(trace)
    np.savez_compressed(store.root/"BASELINE_INPUT_PULLBACK.npz",input_bar=bx,
                        **{"anchor_"+k:v for k,v in bp.items()})
    write_json(store.root/"BASELINE_INPUT_PULLBACK.json",{
        "loss":baseline_loss,"counts":baseline_counts,"diagnostics":bd})
    for name in ("encoder_prepare","initial_state","qvi_step","actor","innovation_kernel"):
        if baseline_counts["counts"][name]["attempted"]:
            raise AssertionError("Baseline input reverse performed a physical forward")
    if baseline_counts["counts"]["initial_reverse"]["completed"]!=1:
        raise AssertionError("The independent baseline initial reverse was not counted")
    rows=[];timings=[];arrays={};baseline_rows=[]
    declared=directions(p,x,reference)
    for index,(name,pd,xd) in enumerate(declared):
        analytic=dot(full,xb,pd,xd)
        arrays[str(index)+"_input"]=xd
        arrays.update({str(index)+"_"+k:v for k,v in pd.items()})
        for h in STEPS:
            measured,base_measured,seconds=finite(store,reference,anchor,p,x,pd,xd,name,h)
            timings.extend(seconds)
            row={"direction":name,"step":h,"analytic":analytic,"finite_difference":measured,
                 "scaled_error":abs(measured-analytic)/max(1.,abs(measured),abs(analytic))}
            rows.append(row);store.journal("external_direction_result",**row)
            if not pd:
                bdot=float(np.sum(bx*xd))
                a=analytic-bdot;f=measured-base_measured
                br={"direction":name,"step":h,"baseline_analytic":bdot,"baseline_difference":base_measured,
                    "constraint_analytic":a,"constraint_difference":f,
                    "baseline_error":abs(bdot-base_measured),"constraint_error":abs(a-f)}
                baseline_rows.append(br);store.journal("baseline_input_result",**br)
            if row["scaled_error"]>TOLERANCE:raise AssertionError("Full external derivative differs")
    np.savez_compressed(store.root/"DECLARED_DIRECTIONS.npz",**arrays)
    if (len(rows)!=30 or len(baseline_rows)!=4
            or max(abs(r["baseline_analytic"]) for r in baseline_rows)<=1e-12
            or max(max(r["baseline_error"],r["constraint_error"]) for r in baseline_rows)>TOLERANCE):
        raise AssertionError("The fixed-input baseline or constraint derivative contract failed")
    controls=[]
    for omission in ABLATIONS[1:]:
        store.journal("before_external_omission",omission=omission)
        with trace_calls(reference,len(x)) as trace:
            bad,bi,details=gradients(reference,base.tree,base.external_objective,anchor.provider,
                                     ablation=omission)
        directory=store.root/(omission+"_reverse");directory.mkdir()
        np.savez_compressed(directory/"returned_gradient.npz",input_bar=bi,
                            **{"parameter_"+k:v for k,v in bad.items()})
        write_json(directory/"returned_reverse.json",{
            "counts":public_counts(trace),"diagnostics":details})
        pd={k:full[k]-bad[k] for k in full};xd=xb-bi
        try:
            norm=math.sqrt(math.fsum(float(np.sum(v*v)) for v in (*pd.values(),xd)))
        except Exception as error:
            write_json(directory/"norm.json",{"status":"calculation_failed","error":repr(error)})
            raise
        write_json(directory/"norm.json",{"status":"computed","finite":math.isfinite(norm),
            "norm":norm if math.isfinite(norm) else repr(norm)})
        if not math.isfinite(norm) or norm<=1e-12:
            raise AssertionError("The fixed fixture does not expose "+omission)
        pd={k:v/norm for k,v in pd.items()};xd=xd/norm
        np.savez_compressed(store.root/(omission+"_direction.npz"),observed=xd,**pd)
        good=dot(full,xb,pd,xd);wrong=dot(bad,bi,pd,xd);checks=[]
        for h in STEPS:
            f,_,seconds=finite(store,reference,anchor,p,x,pd,xd,omission,h);timings.extend(seconds)
            row={"step":h,"complete":good,"omitted":wrong,"finite_difference":f,
                 "complete_error":abs(good-f),"omitted_error":abs(wrong-f)}
            checks.append(row);store.journal("external_omission_result",omission=omission,**row)
            if row["complete_error"]>TOLERANCE or row["omitted_error"]<=max(1e-12,20*row["complete_error"]):
                raise AssertionError("The omitted-chain control was not discriminating")
        controls.append({"omission":omission,"gradient_difference_norm":norm,"checks":checks,
                         "diagnostics":details,"calls":public_counts(trace)})
    result={"status":"passed","declared_directions":15,"comparisons":30,"step_sizes":STEPS,
        "baseline_input_comparisons":4,"omitted_controls":6,"omitted_comparisons":12,
        "finite_difference_forward_calls":84,"tolerance":TOLERANCE,"rows":rows,
        "baseline_input_rows":baseline_rows,"baseline_calls":baseline_counts,
        "baseline_diagnostics":bd,"baseline_loss":baseline_loss,"controls":controls,
        "maximum_scaled_error":max(r["scaled_error"] for r in rows),
        "f_max":max(timings),"timing_scope":"actual complete two-row forward+terminal scoring; not a worst-case bound"}
    write_json(store.root/"EXTERNAL_VJP_QUALIFICATION.json",result)
    return result

