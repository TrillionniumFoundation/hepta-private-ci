"""Continuous-law enclosure for one frozen export; no PDE recomputation."""
import bisect
import hashlib
import json
import resource
import sys
import time
import traceback
sys.set_int_max_str_digits(100000)  # Trusted generated rational output, per-process budget.
from fractions import Fraction as F
from pathlib import Path
import numpy as np
import exact_cell_bounds as C
import continuous_panel_support as S
import rigorous_weight_bounds as W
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
    (P/name).write_text(json.dumps(obj,indent=2,default=encode)+"\n")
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
    if inp["dual"]!=PROTOCOL["fixed_dual"] or not 0<T<=scalar(pb["refractory"]):
        raise ValueError("input scope mismatch")
    with np.load(DATA/"FIELDS.npz",allow_pickle=False) as loaded:
        arrays={name:loaded[name] for name in loaded.files}
    if any(np.any(~np.isfinite(a)) for a in arrays.values()):
        raise ValueError("nonfinite input")
    times=arrays["times"]; positions=arrays["positions"]; policies=arrays["policy"]
    ti=PROTOCOL["time_indices"]; xi=PROTOCOL["space_indices"]
    ts=[scalar(times[i]) for i in ti]; xs=[scalar(positions[j]) for j in xi]
    if ts[-1]!=T or xs[0]!=0 or not all(a<b for a,b in zip(ts,ts[1:])) or not all(a<b for a,b in zip(xs,xs[1:])):
        raise ValueError("partition mismatch")
    if scalar(np.min(policies)) < -U or scalar(np.max(policies)) > U:
        raise ValueError("interpolation amplitude not admitted")
    jets={}
    for label in PROTOCOL["field_labels"]:
        f=arrays[label]; fs=np.gradient(f,times,axis=0,edge_order=2)
        fx=np.gradient(f,positions,axis=1,edge_order=2)
        fs[:,0]=0.; fs[:,-1]=0.
        fsx=np.gradient(fx,times,axis=0,edge_order=2)
        full=np.stack([f,fs,fx,fsx],axis=-1)
        jets[label]=full[np.ix_(ti,xi)]
    np.savez_compressed(P/"RECONSTRUCTION.npz",times=np.asarray([float(t) for t in ts]),
                        positions=np.asarray([float(y) for y in xs]),**jets)
    cells={}
    for i in range(len(ts)-1):
        for j in range(len(xs)-1):
            dt,dx=ts[i+1]-ts[i],xs[j+1]-xs[j]; fields={}
            for label in PROTOCOL["field_labels"]:
                node=[[[scalar(v) for v in jets[label][a,b]] for b in (j,j+1)] for a in (i,i+1)]
                fields[label]=C.hermite_cell(node,dt,dx)
            cells[i,j]=fields
    join_count=0
    for (i,j),fields in cells.items():
        for axis,neighbor,sa,sb in [
            (1,(i,j+1),xs[j+1]-xs[j],xs[j+2]-xs[j+1] if j+2<len(xs) else 1),
            (0,(i+1,j),ts[i+1]-ts[i],ts[i+2]-ts[i+1] if i+2<len(ts) else 1)]:
            if neighbor in cells:
                for label in fields:
                    report=C.join_report(fields[label],cells[neighbor][label],axis,sa,sb)
                    if not report["passed"]: raise ArithmeticError("full interface join failed")
                    join_count+=1
    root_j=min(len(xs)-2,max(0,bisect.bisect_right(xs,x)-1))
    root_fields=cells[len(ts)-2,root_j]
    root={name:S.evaluate(field,1,(x-xs[root_j])/(xs[root_j+1]-xs[root_j]))
          for name,field in root_fields.items()}
    digits=PROTOCOL["rational_digits"]; holder=tuple(PROTOCOL["holder_p"])
    param=dict(start=x,beta=B,diffusion=D,digits=digits)
    def transport(errors,masses,span,end):
        return W.transported_error_bound(errors,masses,span=span,time_end=end,bound=U,
            diffusion=D,holder_p=holder,digits=digits)["upper"]
    total={name:F(0) for name in ["risk_plus","risk_minus","energy_plus","energy_minus",
                                  "value_plus","value_minus","advantage"]}
    blocks=[]; boundary={name:F(0) for name in root}
    started=time.perf_counter()
    for i in range(len(ts)-1):
        t0,t1=T-ts[i+1],T-ts[i]; dt=t1-t0; masses=[]
        block={name:[] for name in total}; widths=[]
        for j in range(len(xs)-1):
            f=cells[i,j]
            selection=policies[max(0,ti[i]-1):min(len(policies),ti[i+1]+1),
                max(1,xi[j])-1:min(len(positions)-2,xi[j+1])]
            low,high=scalar(np.min(selection)),scalar(np.max(selection))
            result=S.interval_policy_cell(f["value"],f["risk"],f["energy"],
                policy_lower=low,policy_upper=high,duration=ts[i+1]-ts[i],width=xs[j+1]-xs[j],
                beta=B,diffusion=D,temperature=lam,bound=U,max_depth=PROTOCOL["bernstein_max_depth"])
            bounds=result["bounds"]
            mass=W.occupation_mass_upper(t0,t1,xs[j],xs[j+1],**param); masses.append(mass)
            for label in ("risk","energy","value"):
                lo,hi=bounds[label+"_residual"]
                block[label+"_plus"].append(max(F(0),-lo))
                block[label+"_minus"].append(max(F(0),hi))
            block["advantage"].append(max(F(0),bounds["policy_advantage"][1]))
            widths.append(high-low)
            records.append(dict(time_cell=i,space_cell=j,remaining=[ts[i],ts[i+1]],
                space=[xs[j],xs[j+1]],policy_interval=[low,high],bounds=bounds,
                passive_occupation_upper=mass))
            if j in (0,len(xs)-2):
                side=0 if j==0 else 1
                target={"value":k if not side else 0,"risk":1 if not side else 0,"energy":0}
                for label in root:
                    trace=S.trace_interval(f[label],1,side)
                    boundary[label]=max(boundary[label],W.lower_boundary_error(trace,target[label]))
        transported={name:transport(errors,masses,dt,t1) for name,errors in block.items()}
        for name,v in transported.items(): total[name]+=v
        blocks.append(dict(index=i,physical_time=[t0,t1],transported=transported,
                           maximum_policy_interval_width=max(widths)))
        save("PANEL_PARTIAL.json",dict(records=records,blocks=blocks,totals=total,complete=False))
        save("PANEL_PROGRESS.json",dict(completed_cells=len(records),completed_slabs=i+1,
                                       elapsed_seconds=time.perf_counter()-started,complete=False))
    s0=ts[0]; end=T-s0
    initial={name:[] for name in ["risk_plus","risk_minus","energy_plus","energy_minus","value_plus","value_minus"]}
    state_masses=[]; initial_records=[]
    emax=r*U*U*s0
    for j in range(len(xs)-1):
        trace={label:S.trace_interval(cells[0,j][label],0,0) for label in root}
        qlo=W.first_hit_lower(B-U,D,s0,xs[j+1],digits)
        qhi=W.first_hit_upper(B+U,D,s0,xs[j],digits)
        domains={"risk":(qlo,qhi),"energy":(F(0),emax),"value":(k*qlo,k*qhi+emax)}
        for label,(lo,hi) in domains.items():
            initial[label+"_plus"].append(max(F(0),hi-trace[label][0]))
            initial[label+"_minus"].append(max(F(0),trace[label][1]-lo))
        mass=W.state_mass_upper(end,xs[j],xs[j+1],**param)
        state_masses.append(mass)
        initial_records.append(dict(space=[xs[j],xs[j+1]],traces=trace,
            true_short_window=domains,passive_state_mass_upper=mass))
    initial_bound={name:transport(values,state_masses,F(1),end) for name,values in initial.items()}
    far_exit=W.first_hit_upper(U-B,D,T,xs[-1]-x,digits)
    far_return=W.first_hit_upper(B+U,D,T,xs[-1],digits)
    far_risk=far_exit*far_return
    far_energy=r*U*U*T*far_exit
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
        completed_cells=len(records),full_interface_checks=join_count,
        continuous_risk_verified=verified,error_bound_inconclusive=not verified,
        fixed_dual=dual,epsilon=epsilon,risk_interval=qrange,energy_interval=erange,
        original_objective_interval=jrange,penalized_optimal_lower=v_lower,
        penalized_policy_upper=policy_c_upper,
        penalized_suboptimality_upper=policy_c_upper-v_lower,
        chance_constrained_objective_lower=chance_lower,
        feasible_policy_chance_suboptimality_upper=(jrange[1]-chance_lower if verified else None),
        matched_risk_newton_gain_verified=False,
        reconstructed_root=root,raw_risk_interval=raw_risk,raw_energy_interval=raw_energy,
        short_window=s0,initial_errors=initial_bound,residual_errors=total,
        boundary_errors=boundary,far_terms=dict(exit_upper=far_exit,return_upper=far_return,
            risk_upper=far_risk,energy_upper=far_energy),
        blocks=blocks,initial_cell_records=initial_records,
        interpretation="Bounds refer only to the specified stage-held continuous delta=1.2 feedback.")
    save("PANEL_CELLS.json",records)
    return summary

def main():
    resource.setrlimit(resource.RLIMIT_CPU,(PROTOCOL["cpu_limit_seconds"],PROTOCOL["cpu_limit_seconds"]))
    started=time.perf_counter()
    source_files=["PANEL_PROTOCOL.json","certify_export.py","exact_cell_bounds.py",
                  "continuous_panel_support.py","rigorous_weight_bounds.py"]
    source=dict(files=[ident(P/name) for name in source_files],input_fields=ident(DATA/"FIELDS.npz"),
                input_json=ident(DATA/"INPUT.json"),python=sys.version,numpy=np.__version__)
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
