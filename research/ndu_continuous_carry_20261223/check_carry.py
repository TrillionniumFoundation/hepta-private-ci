"""Prospective compact interface checks. No data, optimizer, or outer runner.
Call run_checks(engine, emit) only after execution GO. emit retains each
JSON-safe record; all F64 arrays are represented by exact original words.
"""
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
import hashlib
import numpy as np
from carry_reference import snapshot, CENTER, SHAPES
import feedback_step

def pack(value):
    if isinstance(value,np.ndarray):
        raw=value.tobytes(order="C")
        return dict(dtype=value.dtype.str,shape=list(value.shape),
                    words_hex=raw.hex(),sha256=hashlib.sha256(raw).hexdigest())
    if is_dataclass(value):
        return dict(type=type(value).__name__,fields={f.name:pack(getattr(value,f.name))
                    for f in fields(value) if f.name not in ("owner","engine")})
    if isinstance(value,Mapping): return {str(k):pack(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)): return [pack(v) for v in value]
    if isinstance(value,np.generic): return value.item()
    if value is None or type(value) in (str,int,float,bool): return value
    raise TypeError("No implicit serialization of a model/reference object")

def direction(value):
    a=np.asarray(value,np.float64)
    v=(np.arange(a.size,dtype=np.float64)%7-3).reshape(a.shape)
    if not np.any(v): v=np.ones_like(a)
    return v/np.linalg.norm(v.ravel())

def branches(engine, transitions):
    c=engine.network.cells[0][0];scale=max(c.scalar.p,-c.scalar.n)
    values=[]
    for t in transitions:
        for trace in t.traces:
            values.extend(a[...,0].ravel() for a in trace.states)
            values.extend(r.stage_states[...,0].ravel() for row in trace.steps for r in row)
    x=np.concatenate(values)
    tag=np.where(x<=c.boundary,0,np.where(x>=c.model.upper,3,
                 np.where(scale*(x-c.boundary)<.01,1,2))).astype(np.uint8)
    margin=min(float(np.min(abs(x-c.boundary))),float(np.min(abs(x-c.model.upper))),
               float(np.min(abs(scale*(x-c.boundary)-.01))))
    return dict(words_hex=tag.tobytes().hex(),nearest_branch_surface=margin)

def run_checks(engine, emit):
    if not callable(emit): raise TypeError("A retaining record sink is required")
    c=engine.network.cells[0][0];drive=c.equilibrium_drive(CENTER,6.2594850859985565)
    z=engine.initial_from_encoder(np.linspace(-.1,.1,32).reshape(2,16))
    u=snapshot([[.2],[-.15]],(2,1),"fixed control")
    coupling=np.arange(16,dtype=np.float64).reshape(4,4)%5/256-1/128
    body=engine.check_body(dict(U_0=np.array([[1],[-1],[2],[-2]])/32,
        bias_0=np.full(4,drive),U_1=coupling,
        bias_1=np.full(4,drive)-coupling@np.full(4,CENTER-c.boundary)))
    seed=snapshot(np.linspace(-.7,.9,32).reshape(2,2,4,2),(2,2,4,2),"terminal seed")
    observations=[]
    def retain(name,passed,data):
        record=dict(name=name,passed=bool(passed),data=pack(data))
        emit(name,record);observations.append(dict(name=name,passed=bool(passed)))
        if not passed: raise AssertionError(name)
    def close(a,b):
        return bool(np.all(abs(a-b)<=2e-12+2e-11*np.maximum(abs(a),abs(b))))
    zero=engine.step(z,u,body,steps=0);az=engine.pullback(zero,seed)
    retain("identity_zero_steps",zero.final.tobytes()==z.tobytes()
           and az.initial.tobytes()==seed.tobytes() and not np.any(az.held_input)
           and all(not np.any(v) for v in az.parameters.values()),dict(trace=zero,adjoint=az))
    whole=engine.step(z,u,body,steps=4)
    first=engine.step(z,u,body,steps=2);second=engine.step(first.final,u,body,steps=2)
    aw=engine.pullback(whole,seed);a2=engine.pullback(second,seed);a1=engine.pullback(first,a2.initial)
    split_ok=(second.final.tobytes()==whole.final.tobytes()
              and first.final.tobytes()==second.initial.tobytes()
              and close(aw.initial,a1.initial) and close(aw.held_input,a1.held_input+a2.held_input)
              and all(close(aw.parameters[k],a1.parameters[k]+a2.parameters[k]) for k in SHAPES))
    retain("fixed_drive_two_plus_two",split_ok,dict(whole=whole,first=first,second=second,
           whole_adjoint=aw,first_adjoint=a1,second_adjoint=a2))
    def raw(values):
        t=engine.step(values["z"],values["u"],values["body"],steps=4)
        return float(np.sum(t.final*seed)),(t,)
    raw_values=dict(z=z,u=u,body=body)
    base_obj,base_traces=raw(raw_values)
    def finite(name,value,gradient,evaluate,baseline_traces):
        d=direction(value);h=2.0**-18
        analytic=float(np.sum(gradient*d));results=[]
        for multiplier in (1.,-1.,.5,-.5):
            changed=snapshot(np.asarray(value)+multiplier*h*d,np.shape(value),name)
            objective,traces=evaluate(changed)
            results.append(dict(multiplier=multiplier,objective=objective,
                                changed=changed,traces=traces,branches=branches(engine,traces)))
            emit(name+"_point_"+str(len(results)-1),pack(results[-1]))
        center=(results[0]["objective"]-results[1]["objective"])/(2*h)
        half=(results[2]["objective"]-results[3]["objective"])/h
        richardson=(4*half-center)/3
        base_branch=branches(engine,baseline_traces)
        same=all(r["branches"]["words_hex"]==base_branch["words_hex"] for r in results)
        allowed=2e-6*(1+abs(analytic))
        finite_numbers=bool(np.isfinite([analytic,center,half,richardson,allowed]).all())
        smooth=base_branch["nearest_branch_surface"]>0 and all(
            r["branches"]["nearest_branch_surface"]>0 for r in results)
        retain(name,same and smooth and finite_numbers and abs(richardson-analytic)<=allowed,
               dict(baseline=value,direction=d,gradient=gradient,analytic=analytic,h=h,
                    center=center,half=half,richardson=richardson,allowed=allowed,
                    baseline_branches=base_branch,perturbations=results))
    for key in ("z","u"):
        finite("raw_"+key,raw_values[key],aw.initial if key=="z" else aw.held_input,
               lambda a,key=key:raw({**raw_values,key:a}),base_traces)
    for key in SHAPES:
        finite("raw_"+key,body[key],aw.parameters[key],
               lambda a,key=key:raw({**raw_values,"body":{**body,key:a}}),base_traces)
    shared=dict(z=z,body=body,w=np.linspace(-.015,.015,44),bias=np.asarray(.05),
                feedback0=np.linspace(-.2,.2,32).reshape(2,16),
                feedback1=np.linspace(.15,-.1,32).reshape(2,16))
    def composed(v):
        t1=feedback_step.step(engine,v["z"],np.array([0,1]),v["feedback0"],np.array([1,1]),
                             np.ones((2,4)),v["body"],v["w"],v["bias"],steps=2)
        t2=feedback_step.step(engine,t1.final,np.array([2,3]),v["feedback1"],np.array([0,0]),
                             np.ones((2,4)),v["body"],v["w"],v["bias"],steps=2)
        return float(np.sum(t2.final*seed)),(t1,t2)
    full_obj,pair=composed(shared)
    b2=feedback_step.pullback(pair[1],seed);b1=feedback_step.pullback(pair[0],b2.initial)
    retain("feedback_baseline",bool(np.any(b1.initial!=b1.physical.initial)),
           dict(objective=full_obj,forward=pair,backward=(b1,b2),
                indirect_initial=b1.initial-b1.physical.initial))
    grads=dict(z=b1.initial,feedback0=b1.feedback,feedback1=b2.feedback,
               w=b1.projection.weight+b2.projection.weight,
               bias=b1.projection.bias+b2.projection.bias)
    physical=tuple(t.physical for t in pair)
    def composite_value(v):
        obj,ts=composed(v)
        return obj,tuple(t.physical for t in ts)
    for key in grads:
        finite("feedback_"+key,shared[key],grads[key],
               lambda a,key=key:composite_value({**shared,key:a}),physical)
    finite("feedback_shared_U_0",body["U_0"],
           b1.physical.parameters["U_0"]+b2.physical.parameters["U_0"],
           lambda a:composite_value({**shared,"body":{**body,"U_0":a}}),physical)
    old=z.tobytes();error=None
    try:
        feedback_step.step(engine,z,np.array([4,4]),shared["feedback0"],np.array([2,2]),
                           np.ones((2,4)),body,shared["w"],shared["bias"],steps=2)
    except ValueError as exc:
        error=dict(type=type(exc).__name__,message=str(exc))
    retain("STOP_is_not_a_feedback_step",error is not None and z.tobytes()==old,
           dict(error=error,state=z,scope="Rejected before physical call by public_features"))
    result=dict(passed=True,checks=len(observations),observations=observations,
                actual_model_or_dataset=False,optimizer_called=False,
                new_profile_numerical_evidence_only=True)
    emit("summary",result)
    return result
