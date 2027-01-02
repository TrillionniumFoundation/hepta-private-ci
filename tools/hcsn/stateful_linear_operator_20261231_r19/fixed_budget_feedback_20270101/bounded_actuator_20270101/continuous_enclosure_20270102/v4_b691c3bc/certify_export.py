"""Rigorous successor enclosure of the same frozen policy; no new PDE solve."""
import bisect
import hashlib
import gzip
import json
import resource
import sys
import time
import traceback
from fractions import Fraction as F
from pathlib import Path
import numpy as np
import exact_cell_bounds as C
import continuous_panel_support as S
import rigorous_weight_bounds as W
sys.set_int_max_str_digits(100000)
P=Path(__file__).resolve().parent
DATA=Path(sys.argv[1]) if len(sys.argv)==2 else Path("/tmp/hcsn-ee51-cont/refined_field_export_v1/run")
PROTOCOL=json.loads((P/"PANEL_PROTOCOL.json").read_text())
records=[]

def scalar(v):
    return F(float(v)) if isinstance(v,np.floating) else C.rational(v)

def encode(v):
    if isinstance(v,F): return str(v)
    if isinstance(v,np.integer): return int(v)
    raise TypeError(type(v).__name__)

def save(name,obj):
    raw=(json.dumps(obj,indent=2,default=encode)+"\n").encode()
    if name.endswith(".gz"):
        raw=gzip.compress(raw,compresslevel=6,mtime=0)
    if len(raw)>PROTOCOL["maximum_artifact_bytes"]:
        raise ValueError("frozen single-artifact size budget exceeded: "+name)
    (P/name).write_bytes(raw)

def ident(path):
    b=path.read_bytes()
    return dict(name=path.name,bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),
        git_blob=hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest())

def compute():
    raw=(DATA/"FIELDS.npz").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PROTOCOL["input_fields_sha256"]:
        raise ValueError("field identity mismatch")
    inp=json.loads((DATA/"INPUT.json").read_text()); pb=inp["problem"]
    B,D,T,x,lam,c,U=map(scalar,[pb[k] for k in
        ["beta","diffusion","horizon","start","temperature","hit_cost","bound"]])
    dual=scalar(inp["dual"]); k=c+dual; r=lam/(4*D); epsilon=scalar(PROTOCOL["epsilon"])
    if (inp["dual"]!=PROTOCOL["fixed_dual"] or not 0<T<=scalar(pb["refractory"])
            or D<=0 or lam<=0 or U<0 or c<0 or dual<0):
        raise ValueError("input scope mismatch")
    with np.load(DATA/"FIELDS.npz",allow_pickle=False) as loaded:
        arrays={name:loaded[name] for name in loaded.files}
    if any(np.any(~np.isfinite(a)) for a in arrays.values()):
        raise ValueError("nonfinite input")
    times=arrays["times"]; positions=arrays["positions"]; policies=arrays["policy"]
    all_times=list(map(scalar,times)); all_positions=list(map(scalar,positions))
    action_table=[[scalar(a) for a in row] for row in policies]
    if policies.shape!=(len(times)-1,len(positions)-2):
        raise ValueError("stage/node table shape mismatch")
    ti=PROTOCOL["time_indices"]; xi=PROTOCOL["space_indices"]
    ts=[all_times[i] for i in ti]; xs=[all_positions[j] for j in xi]
    factors=PROTOCOL["space_subdivisions"]; nt=PROTOCOL["time_subdivisions"]
    if (ts[-1]!=T or xs[0]!=0 or len(factors)!=len(xs)-1 or nt!=2
            or not all(type(v) is int and 1<=v<=8 for v in factors)
            or not 0<ts[0] or not all(a<b for a,b in zip(ts,ts[1:]))
            or not all(a<b for a,b in zip(xs,xs[1:]))
            or not all(a<b for a,b in zip(all_times,all_times[1:]))
            or not all(a<b for a,b in zip(all_positions,all_positions[1:]))):
        raise ValueError("partition mismatch")
    if scalar(np.min(policies))<0 or scalar(np.max(policies))>U:
        raise ValueError("nonnegative interpolation amplitude not admitted")
    reconstruction_bytes=(DATA/"RECONSTRUCTION.npz").read_bytes()
    if hashlib.sha256(reconstruction_bytes).hexdigest()!=PROTOCOL["original_reconstruction_sha256"]:
        raise ValueError("original cubic reconstruction byte identity mismatch")
    with np.load(DATA/"RECONSTRUCTION.npz",allow_pickle=False) as loaded:
        reconstruction={name:loaded[name] for name in loaded.files}
    if ([scalar(t) for t in reconstruction["times"]]!=ts
            or [scalar(y) for y in reconstruction["positions"]]!=xs):
        raise ValueError("original reconstruction coordinates differ")
    jets={label:reconstruction[label] for label in PROTOCOL["field_labels"]}
    if any(a.shape!=(len(ts),len(xs),4) or np.any(~np.isfinite(a)) for a in jets.values()):
        raise ValueError("original jet table shape/finiteness mismatch")
    (P/"RECONSTRUCTION.npz").write_bytes(reconstruction_bytes)
    cells={}
    for i in range(len(ts)-1):
        for j in range(len(xs)-1):
            dt,dx=ts[i+1]-ts[i],xs[j+1]-xs[j]; fields={}
            for label in PROTOCOL["field_labels"]:
                node=[[[scalar(v) for v in jets[label][a,b]] for b in (j,j+1)] for a in (i,i+1)]
                fields[label]=C.hermite_cell(node,dt,dx)
            cells[i,j]=fields
    original_joins=0
    for (i,j),fields in cells.items():
        for axis,neighbor,sa,sb in [
            (1,(i,j+1),xs[j+1]-xs[j],xs[j+2]-xs[j+1] if j+2<len(xs) else 1),
            (0,(i+1,j),ts[i+1]-ts[i],ts[i+2]-ts[i+1] if i+2<len(ts) else 1)]:
            if neighbor in cells:
                for label in fields:
                    if not C.join_report(fields[label],cells[neighbor][label],axis,sa,sb)["passed"]:
                        raise ArithmeticError("original full interface join failed")
                    original_joins+=1
    restricted={}; internal_joins=0
    for (i,j),fields in cells.items():
        nx=factors[j]; coverage=F(0)
        for a in range(nt):
            for b in range(nx):
                restricted[i,a,j,b]={label:S.restrict_cell(field,F(a,nt),F(a+1,nt),
                    F(b,nx),F(b+1,nx)) for label,field in fields.items()}
                coverage+=F(1,nt*nx)
        if coverage!=1:
            raise ArithmeticError("restricted coverage incomplete")
        for a in range(nt):
            for b in range(nx):
                for axis,neighbor,scale in [
                    (0,(i,a+1,j,b),(ts[i+1]-ts[i])/nt),
                    (1,(i,a,j,b+1),(xs[j+1]-xs[j])/nx)]:
                    if neighbor in restricted:
                        for label in fields:
                            if not C.join_report(restricted[i,a,j,b][label],
                                restricted[neighbor][label],axis,scale,scale)["passed"]:
                                raise ArithmeticError("internal exact restriction join failed")
                            internal_joins+=1
    root_j=min(len(xs)-2,max(0,bisect.bisect_right(xs,x)-1))
    root_fields=cells[len(ts)-2,root_j]
    root={name:S.evaluate(field,1,(x-xs[root_j])/(xs[root_j+1]-xs[root_j]))
          for name,field in root_fields.items()}
    digits=PROTOCOL["rational_digits"]; holder=tuple(PROTOCOL["holder_p"])
    reference_control=U/2; radius=U/2
    param=dict(start=x,beta=B-reference_control,diffusion=D,digits=digits)
    def transport(errors,masses,span,end):
        return W.transported_error_bound(errors,masses,span=span,time_end=end,
            bound=radius,diffusion=D,holder_p=holder,digits=digits)["upper"]
    total={name:F(0) for name in ["risk_plus","risk_minus","energy_plus","energy_minus",
                                  "value_plus","value_minus","advantage"]}
    blocks=[]; cell_parts=[]; boundary={name:F(0) for name in root}
    started=time.perf_counter()
    for i in range(len(ts)-1):
        first_record=len(records)
        for a in range(nt):
            slo=ts[i]+(ts[i+1]-ts[i])*F(a,nt)
            shi=ts[i]+(ts[i+1]-ts[i])*F(a+1,nt)
            t0,t1=T-shi,T-slo; dt=t1-t0; masses=[]
            block={name:[] for name in total}; widths=[]
            for j in range(len(xs)-1):
                nx=factors[j]
                for b in range(nx):
                    xlo=xs[j]+(xs[j+1]-xs[j])*F(b,nx)
                    xhi=xs[j]+(xs[j+1]-xs[j])*F(b+1,nx)
                    f=restricted[i,a,j,b]
                    action=S.stage_linear_policy_interval(action_table,all_times,all_positions,
                        remaining_lower=slo,remaining_upper=shi,space_lower=xlo,space_upper=xhi)
                    low,high=action["lower"],action["upper"]
                    result=S.interval_policy_cell(f["value"],f["risk"],f["energy"],
                        policy_lower=low,policy_upper=high,duration=shi-slo,width=xhi-xlo,
                        beta=B,diffusion=D,temperature=lam,bound=U,
                        max_depth=PROTOCOL["bernstein_max_depth"])
                    bounds=result["bounds"]
                    mass=W.occupation_mass_upper(t0,t1,xlo,xhi,**param); masses.append(mass)
                    for label in ("risk","energy","value"):
                        lo,hi=bounds[label+"_residual"]
                        block[label+"_plus"].append(max(F(0),-lo))
                        block[label+"_minus"].append(max(F(0),hi))
                    block["advantage"].append(max(F(0),bounds["policy_advantage"][1]))
                    widths.append(high-low)
                    records.append(dict(time_cell=i,time_subcell=a,space_cell=j,space_subcell=b,
                        remaining=[slo,shi],space=[xlo,xhi],policy_interval=[low,high],
                        action_overlap=action,bounds=bounds,reference_occupation_upper=mass))
                    if (j==0 and b==0) or (j==len(xs)-2 and b==nx-1):
                        side=0 if j==0 else 1
                        target={"value":k if not side else 0,"risk":1 if not side else 0,"energy":0}
                        for label in root:
                            trace=S.trace_interval(f[label],1,side)
                            boundary[label]=max(boundary[label],W.lower_boundary_error(trace,target[label]))
            transported={name:transport(errors,masses,dt,t1) for name,errors in block.items()}
            for name,v in transported.items():
                total[name]+=v
            blocks.append(dict(index=len(blocks),parent_time_cell=i,time_subcell=a,
                physical_time=[t0,t1],transported=transported,
                maximum_policy_interval_width=max(widths)))
        part_name="PANEL_CELL_BLOCK_%03d.json.gz"%i
        save(part_name,records[first_record:])
        cell_parts.append(dict(**ident(P/part_name),record_count=len(records)-first_record,
            first_record=first_record,last_record_exclusive=len(records)))
        save("PANEL_PARTIAL.json",dict(completed_cells=len(records),blocks=blocks,totals=total,complete=False))
        save("PANEL_PROGRESS.json",dict(completed_cells=len(records),completed_slabs=len(blocks),
            elapsed_seconds=time.perf_counter()-started,complete=False))
    if len(records)!=PROTOCOL["planned_cells"]:
        raise ArithmeticError("complete partition count mismatch")
    s0=ts[0]; end=T-s0; nf=PROTOCOL["initial_trace_subdivisions"]
    if type(nf) is not int or nf!=8:
        raise ValueError("frozen initial-trace subdivision required")
    initial={name:[] for name in ["risk_plus","risk_minus","energy_plus","energy_minus","value_plus","value_minus"]}
    state_masses=[]; initial_records=[]; emax=r*U*U*s0
    for j in range(len(xs)-1):
        for b in range(nf):
            xlo=xs[j]+(xs[j+1]-xs[j])*F(b,nf)
            xhi=xs[j]+(xs[j+1]-xs[j])*F(b+1,nf)
            trace={label:S.trace_interval(S.restrict_cell(cells[0,j][label],0,1,
                F(b,nf),F(b+1,nf)),0,0) for label in root}
            qlo=W.first_hit_lower(B-U,D,s0,xhi,digits)
            qhi=W.reflection_first_hit_upper(B,D,s0,xlo,digits)
            domains={"risk":(qlo,qhi),"energy":(F(0),emax),"value":(k*qlo,k*qhi+emax)}
            for label,(lo,hi) in domains.items():
                initial[label+"_plus"].append(max(F(0),hi-trace[label][0]))
                initial[label+"_minus"].append(max(F(0),trace[label][1]-lo))
            mass=W.state_mass_upper(end,xlo,xhi,**param); state_masses.append(mass)
            initial_records.append(dict(parent_space_cell=j,space_subcell=b,space=[xlo,xhi],
                traces=trace,true_short_window=domains,reference_state_mass_upper=mass))
    save("PANEL_INITIAL_CELLS.json.gz",initial_records)
    initial_bound={name:transport(values,state_masses,F(1),end) for name,values in initial.items()}
    far_exit=W.first_hit_upper(U-B,D,T,xs[-1]-x,digits)
    far_return=W.first_hit_upper(B+U,D,T,xs[-1],digits)
    far_risk=far_exit*far_return; far_energy=r*U*U*T*far_exit
    far_penalty=k*far_risk+far_energy
    raw_risk=[root["risk"]-initial_bound["risk_minus"]-total["risk_minus"]-boundary["risk"],
              root["risk"]+initial_bound["risk_plus"]+total["risk_plus"]+boundary["risk"]+far_risk]
    raw_energy=[root["energy"]-initial_bound["energy_minus"]-total["energy_minus"]-boundary["energy"],
                root["energy"]+initial_bound["energy_plus"]+total["energy_plus"]+boundary["energy"]+far_energy]
    qrange=[max(F(0),raw_risk[0]),min(F(1),raw_risk[1])]
    erange=[max(F(0),raw_energy[0]),min(r*U*U*T,raw_energy[1])]
    if qrange[0]>qrange[1] or erange[0]>erange[1]:
        raise ArithmeticError("continuous enclosure contradicts physical range")
    jrange=[c*qrange[0]+erange[0],c*qrange[1]+erange[1]]
    v_lower=max(F(0),k*W.first_hit_lower(B-U,D,T,x,digits),
        root["value"]-initial_bound["value_minus"]-total["value_minus"]-boundary["value"])
    policy_c_upper=min(k*qrange[1]+erange[1],
        root["value"]+initial_bound["value_plus"]+total["value_plus"]+total["advantage"]+boundary["value"]+far_penalty)
    if policy_c_upper<v_lower:
        raise ArithmeticError("policy cost upper below optimal cost lower")
    chance_lower=max(F(0),v_lower-dual*epsilon)
    verified=qrange[1]<=epsilon
    summary=dict(protocol=PROTOCOL["id"],complete_validated_coverage=True,
        completed_cells=len(records),original_full_interface_checks=original_joins,
        internal_restriction_interface_checks=internal_joins,
        full_interface_checks=original_joins+internal_joins,
        continuous_risk_verified=verified,error_bound_inconclusive=not verified,
        fixed_dual=dual,epsilon=epsilon,risk_interval=qrange,energy_interval=erange,
        original_objective_interval=jrange,penalized_optimal_lower=v_lower,
        penalized_policy_upper=policy_c_upper,penalized_suboptimality_upper=policy_c_upper-v_lower,
        chance_constrained_objective_lower=chance_lower,
        feasible_policy_chance_suboptimality_upper=(jrange[1]-chance_lower if verified else None),
        matched_risk_newton_gain_verified=False,
        reconstructed_root=root,raw_risk_interval=raw_risk,raw_energy_interval=raw_energy,
        short_window=s0,initial_errors=initial_bound,residual_errors=total,boundary_errors=boundary,
        far_terms=dict(exit_upper=far_exit,return_upper=far_return,risk_upper=far_risk,energy_upper=far_energy),
        blocks=blocks,initial_cell_records=dict(**ident(P/"PANEL_INITIAL_CELLS.json.gz"),
            record_count=len(initial_records)),
        transport_reference=dict(constant_control=reference_control,relative_control_radius=radius,
            optimal_class_reduction="nonnegative positive-part control stopped at the original virtual hit"),
        interpretation="Only the original stage-held continuous delta=1.2 feedback is assessed.")
    save("PANEL_CELLS_MANIFEST.json",dict(complete=True,record_count=len(records),
        parts=cell_parts,ordering="parent time cell, time subdivision, space cell, space subdivision",
        exact_coverage="All source cells partitioned without gaps; partial boundaries inherit original C1."))
    return summary

def main():
    resource.setrlimit(resource.RLIMIT_CPU,(PROTOCOL["cpu_limit_seconds"],PROTOCOL["cpu_limit_seconds"]))
    started=time.perf_counter()
    source_files=["PANEL_PROTOCOL.json","certify_export.py","exact_cell_bounds.py",
                  "continuous_panel_support.py","rigorous_weight_bounds.py"]
    source=dict(files=[ident(P/name) for name in source_files],input_fields=ident(DATA/"FIELDS.npz"),
                input_json=ident(DATA/"INPUT.json"),
                input_original_reconstruction=ident(DATA/"RECONSTRUCTION.npz"),
                python=sys.version,numpy=np.__version__)
    save("PANEL_SOURCE.json",source)
    result=dict(protocol=PROTOCOL["id"],complete_validated_coverage=False,errors=[])
    try:
        if source["input_json"]["sha256"]!="eeecbe8b35ea87454c2eb49360638609fb05929cdbb98c021fd1bf98707797ec":
            raise ValueError("input JSON identity mismatch")
        result.update(compute())
    except Exception:
        result["errors"].append(traceback.format_exc())
    result["elapsed_seconds"]=time.perf_counter()-started
    result["source"]=source
    if (P/"RECONSTRUCTION.npz").exists():
        result["reconstruction_identity"]=ident(P/"RECONSTRUCTION.npz")
    save("PANEL_RESULT.json",result)
    selected={name:result.get(name) for name in
              ["complete_validated_coverage","completed_cells","continuous_risk_verified",
               "error_bound_inconclusive","elapsed_seconds","errors"]}
    for name in ("risk_interval","energy_interval","original_objective_interval",
                 "penalized_optimal_lower","penalized_suboptimality_upper"):
        if name in result:
            v=result[name]; selected[name]=[float(a) for a in v] if isinstance(v,list) else float(v)
    print(json.dumps(selected))
    return 0 if result["complete_validated_coverage"] and not result["errors"] else 1
if __name__=="__main__":
    raise SystemExit(main())
