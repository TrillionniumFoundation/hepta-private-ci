"""Fixed finite directions. Domain masks depend only on the original inputs."""
import math
import numpy as np
import modal_actuators as act
import modal_proposals as proposals
import gain_directions as old
import gain_parent as parents
from natural400_common import owned,seal
from h2_calls import call,keep
import am_contract as C

def build(owner,control,parent_rows,packets):
    inherited=old.build(owner,control,parent_rows,packets)
    rows=[]
    for row,(parent,packet) in enumerate(zip(parent_rows,packets)):
        rr=[];oo=[]
        for m,shape in enumerate(C.SHAPES):
            r=np.array(inherited["rows"][row]["raw"][m],copy=True)
            if m==0:o=np.array(r,copy=True)
            else:
                o=-np.array(r,copy=True)
                outside=(parent["outputs"][m]-C.STEP*np.abs(o)<-1)|(parent["outputs"][m]+C.STEP*np.abs(o)>1)
                o=np.where(outside,0.,o)
            rr.append(owned(r));oo.append(owned(o))
        item={"physical":inherited["rows"][row]["physical"],
              "raw":tuple(rr),"output":tuple(oo),"parent_identity":parent["identity"]}
        if not np.any(item["physical"]) or not any(np.any(x) for x in rr+oo):
            raise ValueError("Fixed domain direction is empty: HOLD, no replacement")
        rows.append(item)
    if not any(np.any(inherited["generator"][n]) for n in C.GENERATOR_NAMES):
        raise ValueError("Fixed generator direction empty: HOLD")
    result={"generator":inherited["generator"],"generator_fixed_edge_masks":inherited["generator_fixed_edge_masks"],
      "gain":inherited["gain"],"duration":C.DIRECTION_SCALE,"rows":tuple(rows),
      "step":C.STEP,"domain_selection":"original bounds and index parity only",
      "text_tangent":"raw and output share the same endpoint perturbation",
      "numeric_tangent":"raw and output are independent product-state coordinates"}
    arrays=tuple(result["generator"].items())+(("gain",result["gain"]),)
    arrays+=tuple(("row%d_physical"%i,x["physical"]) for i,x in enumerate(rows))
    arrays+=tuple(("row%d_%s%d"%(i,k,m),a) for i,x in enumerate(rows) for k in ("raw","output") for m,a in enumerate(x[k]))
    result["identity"]=seal("active-mask-fixed-directions",arrays)
    return result

def owner_endpoint(base,owner,control,definition,sign,source_sha,retain,*,inactive_mask=None):
    if type(sign) is not int or sign not in (-1,1):raise ValueError("Fixed endpoint sign")
    direction={}
    for i,n in enumerate(proposals.NAMES):
        value=definition["generator"][n]
        selected=i<8 and (inactive_mask is None or not (inactive_mask & (1<<(i//2))))
        direction[n]=owned(sign*value if selected else np.zeros_like(value))
    if not any(np.any(x) for x in direction.values()):raise ValueError("Empty fixed owner endpoint: HOLD")
    q=call(retain,"active.owner_endpoint",lambda:proposals.propose(base,owner,control,direction,
       step=C.STEP,proposal_source="preregistered_finite_direction",
       proposal_source_sha256=source_sha,retain=lambda x:keep(retain,"active.owner_endpoint.partial",x)))
    if any(x["clipped_words"] for x in q["changes"]):raise ValueError("Fixed owner endpoint clipped: HOLD")
    if q["actuator"].identity==owner.identity:raise ValueError("Endpoint must have a new exact owner identity")
    for i,x in enumerate(q["changes"]):
        if (i>=8 or inactive_mask is not None and inactive_mask & (1<<(i//2))) and x["changed_words"]:
            raise ValueError("Inactive-owner endpoint changed an active or frozen block")
    return q

def raw_output_endpoint(base,packet,parent,row_direction,sign,retain):
    keep(retain,"active.product_endpoint.request",{"parent":parent,"direction":row_direction,"sign":sign,"step":C.STEP})
    raws=[];outputs=[]
    for m in range(4):
        raws.append(owned(parent["raws"][m]+(sign*C.STEP)*row_direction["raw"][m]))
        outputs.append(owned(parent["outputs"][m]+(sign*C.STEP)*row_direction["output"][m]))
    result=dict(parent,raws=tuple(raws),outputs=tuple(outputs),kind="fixed-product-raw-output-endpoint")
    result["identity"]=parents.identity(result)
    keep(retain,"active.product_endpoint.return",result)
    return parents.validate(base,packet,result)

def directional(reverse,definition,row,mask):
    p=old.parameter_arrays(reverse["parameters"]);d=definition["rows"][row]
    return {"generator":math.fsum(old.dot(p[n],definition["generator"][n]) for n in C.GENERATOR_NAMES),
      "gain":math.fsum(reverse["gain"][m]*float(definition["gain"][m]) for m in C.active_modes(mask)),
      "duration":reverse["duration"]*definition["duration"],
      "physical":old.dot(reverse["parent_physical"]["boundary"],d["physical"]),
      "raw_output":math.fsum(old.dot(reverse["parent_raw"][m],d["raw"][m])+
                            old.dot(reverse["parent_output"][m],d["output"][m]) for m in range(4))}

def compare(plus,minus,analytic):
    fd=(plus-minus)/(2*C.STEP);error=abs(fd-analytic)
    tolerance=C.FD_ATOL+C.FD_RTOL*max(abs(fd),abs(analytic))
    return {"plus":plus,"minus":minus,"step":C.STEP,"analytic":analytic,
      "finite_difference":fd,"absolute_error":error,"tolerance":tolerance,
      "atol":C.FD_ATOL,"rtol":C.FD_RTOL,
      "passed":bool(all(math.isfinite(v) for v in (fd,analytic,error,tolerance)) and error<=tolerance),
      "scope":"two fixed masks, two fixed rows, five fixed smooth directions; no boundary derivative or uniform theorem",
      "relative_accuracy_claim_for_near_zero_signal":False}
